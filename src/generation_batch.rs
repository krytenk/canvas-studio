//! Durable, serial personal generation. No batch bypasses per-call Modal guards.
use crate::model::*;
use serde_json::{json, Value};
use std::{fs, path::PathBuf, time::Duration};
fn dir() -> Result<PathBuf, String> {
    let p = crate::generation::root().join("batches");
    fs::create_dir_all(&p).map_err(|e| e.to_string())?;
    Ok(p)
}
fn lock() -> Result<fs::File, String> {
    let f = fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(dir()?.join("queue.lock"))
        .map_err(|e| e.to_string())?;
    f.lock().map_err(|e| e.to_string())?;
    Ok(f)
}
fn path(id: &str) -> Result<PathBuf, String> {
    if !id.starts_with("batch-")
        || id.len() > 90
        || !id.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-')
    {
        return Err("Invalid series identity".into());
    }
    Ok(dir()?.join(format!("{id}.json")))
}
fn read(id: &str, doc: &str) -> Result<Value, String> {
    let v: Value = serde_json::from_slice(&fs::read(path(id)?).map_err(|e| e.to_string())?)
        .map_err(|e| e.to_string())?;
    if v["document_id"] != doc {
        return Err("This series belongs to another document".into());
    }
    Ok(v)
}
fn write(v: &Value) -> Result<(), String> {
    let p = path(v["id"].as_str().ok_or("Missing series identity")?)?;
    let tmp = p.with_extension(format!("{}.tmp", generate_document_id()));
    fs::write(&tmp, serde_json::to_vec(v).unwrap()).map_err(|e| e.to_string())?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&tmp, fs::Permissions::from_mode(0o600)).map_err(|e| e.to_string())?;
    }
    fs::rename(tmp, p).map_err(|e| e.to_string())
}
fn live(v: &Value) -> bool {
    v["owner_pid"]
        .as_u64()
        .is_some_and(|pid| PathBuf::from("/proc").join(pid.to_string()).exists())
}
fn moving(v: &Value) -> bool {
    ["running", "pause_requested", "stop_requested"].contains(&v["state"].as_str().unwrap_or(""))
}
fn all() -> Result<Vec<Value>, String> {
    let mut rows = Vec::new();
    for e in fs::read_dir(dir()?).map_err(|e| e.to_string())? {
        let p = e.map_err(|e| e.to_string())?.path();
        if p.extension().and_then(|s| s.to_str()) == Some("json") {
            rows.push(
                serde_json::from_slice(&fs::read(p).map_err(|e| e.to_string())?)
                    .map_err(|e| e.to_string())?,
            );
        }
    }
    Ok(rows)
}
pub(crate) fn active() -> Result<bool, String> {
    Ok(all()?.iter().any(|v| moving(v) && live(v)))
}
pub(crate) fn has_unfinished(doc: &str) -> Result<bool, String> {
    Ok(all()?.iter().any(|v| {
        v["document_id"] == doc
            && !["complete", "cancelled"].contains(&v["state"].as_str().unwrap_or(""))
    }))
}
fn summary(mut v: Value) -> Value {
    v.as_object_mut().unwrap().remove("request");
    if let Some(rows) = v["shots"].as_array_mut() {
        for r in rows {
            r.as_object_mut().unwrap().remove("request");
        }
    }
    if moving(&v) && !live(&v) {
        v["state"] = json!("paused");
        v["message"] = json!(
            "Previous session closed. Resume checks the saved shot before submitting anything new."
        );
    }
    v
}
pub(crate) fn list(doc: &str) -> Result<Value, String> {
    let mut rows: Vec<_> = all()?
        .into_iter()
        .filter(|v| v["document_id"] == doc)
        .map(summary)
        .collect();
    rows.sort_by(|a, b| b["id"].as_str().cmp(&a["id"].as_str()));
    Ok(json!({"batches":rows}))
}
fn prepare(project: &Project, v: &Value) -> Result<Vec<Value>, String> {
    let shots = v["shots"].as_array().ok_or("Add one shot per line")?;
    if !(1..=8).contains(&shots.len()) {
        return Err("Use one to eight shots per series".into());
    }
    let mut base = v["request"]
        .as_object()
        .cloned()
        .ok_or("Use generation settings")?;
    let allowed = [
        "model_id",
        "prompt",
        "negative_prompt",
        "width",
        "height",
        "steps",
        "guidance",
        "seed",
        "precision",
        "quantization",
        "offload",
        "device",
        "content_mode",
        "use",
        "license_acknowledged",
        "download_limit_gb",
        "frames",
        "fps",
        "timeout",
        "reference_page",
        "reference_id",
        "reference_ids",
        "reference_strength",
        "reference_fit",
        "adapter",
        "compute",
        "operation",
    ];
    if base.keys().any(|k| !allowed.contains(&k.as_str())) {
        return Err("Unknown series generation setting".into());
    }
    if base.get("compute").and_then(Value::as_str) != Some("modal") {
        return Err(
            "Credit-bounded series currently use Modal. Choose Modal in Connection settings".into(),
        );
    }
    let sources = ["reference_page", "reference_id", "reference_ids"]
        .iter()
        .filter(|k| base.contains_key(**k))
        .count();
    if sources > 1 {
        return Err("Choose one reference source".into());
    }
    if let Some(page) = base.remove("reference_page") {
        let page = page.as_u64().ok_or("Choose a design page")?;
        let bytes = crate::studio_catalog::thumbnail(project, page as usize, 1600)?;
        let r = crate::generation::upload_reference(&project.document_id, &bytes)?;
        base.insert("reference_ids".into(), json!([r["id"]]));
    }
    if let Some(id) = base.remove("reference_id") {
        base.insert("reference_ids".into(), json!([id]));
    }
    let common = base
        .get("prompt")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_string();
    if common.is_empty() {
        return Err("Describe the shared character and style first".into());
    }
    let seed = base.get("seed").and_then(Value::as_u64).unwrap_or(20261127);
    let mut out = Vec::new();
    let mut revision: Option<Value> = None;
    for (i, shot) in shots.iter().enumerate() {
        let text = shot.as_str().ok_or("Use text shot descriptions")?.trim();
        if text.is_empty() || text.len() > 2000 {
            return Err("Each shot needs 1–2000 characters".into());
        }
        let mut req = Value::Object(base.clone());
        req["operation"] = json!("validate");
        req["document_id"] = json!(project.document_id);
        req["prompt"] = json!(format!("{common}\n\nShot direction: {text}"));
        req["timeout"] = json!(900);
        if v["vary_seed"] == true {
            req["seed"] = json!(seed
                .checked_add(i as u64)
                .filter(|n| *n <= u32::MAX as u64)
                .ok_or("Series seeds exceed the supported range")?);
        }
        if let Some(ref rev) = revision {
            req["expected_model_revision"] = rev.clone();
        }
        let checked = crate::media_service::sync_worker(
            json!({"op":"ai","request":req,"python":crate::generation::python()?}),
        )?;
        if checked["credit_status"]["ready"] != true {
            return Err(checked["credit_status"]["reason"]
                .as_str()
                .unwrap_or("Review your Modal allowance")
                .into());
        }
        revision = Some(checked["model_revision"].clone());
        req["expected_model_revision"] = checked["model_revision"].clone();
        req["operation"] = json!("create");
        req.as_object_mut().unwrap().remove("document_id");
        out.push(json!({"direction":text,"state":"queued","request":req,"attempt":0}));
    }
    Ok(out)
}
pub(crate) fn action(project: &Project, revision: u64, v: &Value) -> Result<Value, String> {
    if !crate::workflows::generation_available() {
        return Err("Generation is disabled in the publishing profile".into());
    }
    let op = v["operation"].as_str().ok_or("Choose a series action")?;
    if op == "create" {
        let cap = match v.get("budget_usd") {
            None => 5.,
            Some(n) => n.as_f64().ok_or("Use a numeric series allowance")?,
        };
        if !cap.is_finite() || !(2.5..=10.).contains(&cap) {
            return Err("Use a series allowance of US$2.50–10 from existing free credits".into());
        }
        let rows = prepare(project, v)?;
        let _guard = lock()?;
        if active()? {
            return Err("A series is already running. Pause it first".into());
        }
        let count = all()?
            .iter()
            .filter(|r| r["document_id"] == project.document_id)
            .count();
        if count >= 30 {
            return Err("This document already has 30 series. Start a new project for more".into());
        }
        let id = format!("batch-{}", generate_document_id());
        let name = v["name"].as_str().unwrap_or("Influencer series").trim();
        if name.is_empty() || name.len() > 100 {
            return Err("Use a series name of 1–100 characters".into());
        }
        let data = json!({"id":id,"document_id":project.document_id,"name":name,"state":"running","owner_pid":std::process::id(),"budget_usd":cap,"shots":rows,"message":"Starting series"});
        write(&data)?;
        launch(project.clone(), revision, id.clone());
        return Ok(summary(data));
    }
    let id = v["id"].as_str().ok_or("Choose a series")?;
    let _guard = lock()?;
    let mut data = read(id, &project.document_id)?;
    match op {
        "pause" => {
            if moving(&data) && live(&data) {
                data["state"] = json!("pause_requested");
                data["message"] = json!("Finishing the current shot, then pausing");
            } else {
                data["state"] = json!("paused");
            }
        }
        "stop" => {
            data["state"] = json!(if live(&data) && moving(&data) {
                "stop_requested"
            } else {
                "cancelled"
            });
            data["message"] = json!("Stopped; completed creations remain available");
            write(&data)?;
            let mut cancellation_error = None;
            for row in data["shots"].as_array().unwrap() {
                if row["state"] == "running" {
                    if let Some(job) = row["job_id"].as_str() {
                        if crate::media_service::job_exists(job)? {
                            if let Err(e) = crate::media_service::cancel(job, &project.document_id)
                            {
                                cancellation_error = Some(e);
                            }
                        }
                    }
                }
            }
            if let Some(error) = cancellation_error {
                data["message"] = json!(format!(
                    "Series stopped. Current-shot cancellation needs review: {error}"
                ));
            }
        }
        "resume" => {
            if let Some(cap) = v.get("budget_usd") {
                let cap = cap
                    .as_f64()
                    .filter(|n| n.is_finite() && (2.5..=10.).contains(n))
                    .ok_or("Use a series allowance of US$2.50–10")?;
                data["budget_usd"] = json!(cap);
            }
            if data["state"] == "complete" || data["state"] == "cancelled" {
                return Err("This series has finished or was stopped".into());
            }
            if active()? {
                return Err("A series is already running".into());
            }
            data["state"] = json!("running");
            data["owner_pid"] = json!(std::process::id());
            data["message"] = json!("Resuming saved progress");
            write(&data)?;
            launch(project.clone(), revision, id.into());
            return Ok(summary(data));
        }
        _ => return Err("Choose create, pause, resume or stop".into()),
    }
    write(&data)?;
    Ok(summary(data))
}
fn launch(project: Project, revision: u64, id: String) {
    std::thread::spawn(move || {
        if let Err(error) = run(&project, revision, &id) {
            if let Ok(_guard) = lock() {
                if let Ok(mut data) = read(&id, &project.document_id) {
                    data["state"] = json!("needs_attention");
                    data["message"] = json!(error);
                    let _ = write(&data);
                }
            }
        }
    });
}
fn run(project: &Project, revision: u64, id: &str) -> Result<(), String> {
    loop {
        {
            let _guard = lock()?;
            let mut data = read(id, &project.document_id)?;
            if data["state"] == "stop_requested" {
                data["state"] = json!("cancelled");
                write(&data)?;
                return Ok(());
            }
            let i = data["shots"]
                .as_array()
                .unwrap()
                .iter()
                .position(|s| s["state"] != "complete");
            let Some(i) = i else {
                data["state"] = json!("complete");
                data["message"] = json!("All shots are ready in Your creations");
                write(&data)?;
                return Ok(());
            };
            if let Some(job) = data["shots"][i]["job_id"].as_str() {
                if !crate::media_service::job_exists(job)? {
                    return Err("Saved shot history is unavailable. No replacement was submitted. Review the original run/output and stop this series before starting a new one.".into());
                }
                let status = crate::media_service::status(job, &project.document_id)?;
                if status["state"] == "complete" {
                    data["shots"][i]["state"] = json!("complete");
                    data["shots"][i]["allowance_usd"] = json!(status["result"]["allowance_usd"]
                        .as_f64()
                        .filter(|n| n.is_finite() && *n >= 0.)
                        .unwrap_or(2.5));
                    data["shots"][i]["output_sha256"] =
                        status["result"]["receipt"]["output_sha256"].clone();
                    write(&data)?;
                    continue;
                }
                if status["state"] == "running" {
                    data["shots"][i]["state"] = json!("running");
                    data["message"] = json!(format!(
                        "Shot {} of {} · {}",
                        i + 1,
                        data["shots"].as_array().unwrap().len(),
                        status["phase"].as_str().unwrap_or("Getting ready")
                    ));
                    write(&data)?;
                } else {
                    if data["shots"][i]["state"] == "running" {
                        data["state"] = json!("needs_attention");
                        data["shots"][i]["state"] = json!("needs_attention");
                        data["message"] = json!(status["error"]
                            .as_str()
                            .unwrap_or("Shot stopped; review and resume"));
                        write(&data)?;
                        return Ok(());
                    }
                    if let Some(run) = status["generation"]["run_id"].as_str() {
                        data["shots"][i]["request"] = json!({"operation":"create","run_id":run});
                    } else {
                        let previous = data["shots"][i]["failed_allowance_usd"]
                            .as_f64()
                            .unwrap_or(0.);
                        data["shots"][i]["failed_allowance_usd"] = json!(previous + 2.5);
                    }
                    data["shots"][i].as_object_mut().unwrap().remove("job_id");
                    write(&data)?;
                    continue;
                }
            } else {
                if data["state"] == "pause_requested" {
                    data["state"] = json!("paused");
                    data["message"] = json!("Paused; completed creations remain available");
                    write(&data)?;
                    return Ok(());
                }
                let spent: f64 = data["shots"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|s| {
                        s["allowance_usd"].as_f64().unwrap_or(0.)
                            + s["failed_allowance_usd"].as_f64().unwrap_or(0.)
                    })
                    .sum();
                if spent + 2.5 > data["budget_usd"].as_f64().unwrap_or(0.) {
                    data["state"] = json!("paused");
                    data["message"]=json!("Series allowance reached. Completed shots are safe; no further job was submitted.");
                    write(&data)?;
                    return Ok(());
                }
                let attempt = data["shots"][i]["attempt"].as_u64().unwrap_or(0) + 1;
                let job = format!("{}-{}-{attempt}", id, i + 1);
                data["shots"][i]["job_id"] = json!(job);
                data["shots"][i]["attempt"] = json!(attempt);
                data["shots"][i]["state"] = json!("running");
                write(&data)?;
                crate::generation::start_identified(
                    project,
                    revision,
                    data["shots"][i]["request"].clone(),
                    Some(&job),
                )?;
            }
        }
        std::thread::sleep(Duration::from_millis(200));
    }
}
