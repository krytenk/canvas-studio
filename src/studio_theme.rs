//! Application chrome only. Never apply these colours to a project's artwork.
use eframe::egui::{self, Color32, Context, FontId, Rounding, Stroke, TextStyle, Vec2};

pub const BACKGROUND: Color32 = Color32::from_rgb(23, 30, 39);
pub const SURFACE: Color32 = Color32::from_rgb(28, 36, 46);
pub const RAISED: Color32 = Color32::from_rgb(37, 47, 59);
pub const BORDER: Color32 = Color32::from_rgb(59, 72, 89);
pub const TEXT: Color32 = Color32::from_rgb(237, 242, 247);
pub const MUTED: Color32 = Color32::from_rgb(175, 188, 203);
pub const ACCENT: Color32 = Color32::from_rgb(148, 226, 202);
pub const SELECTED: Color32 = Color32::from_rgb(36, 77, 70);

pub fn apply(ctx: &Context) {
    crate::model::font_registry::register_egui_fonts(ctx);
    let loaded = egui::Id::new("studio-image-loaders");
    if !ctx.data(|d| d.get_temp::<bool>(loaded).unwrap_or(false)) {
        egui_extras::install_image_loaders(ctx);
        ctx.data_mut(|d| d.insert_temp(loaded, true));
    }
    let mut visuals = egui::Visuals::dark();
    visuals.window_fill = SURFACE;
    visuals.panel_fill = BACKGROUND;
    visuals.extreme_bg_color = Color32::from_rgb(20, 28, 37);
    visuals.faint_bg_color = RAISED;
    visuals.override_text_color = None;
    visuals.hyperlink_color = ACCENT;
    visuals.window_stroke = Stroke::new(1_f32, BORDER);
    visuals.widgets.noninteractive.bg_fill = SURFACE;
    visuals.widgets.noninteractive.bg_stroke = Stroke::new(1_f32, BORDER);
    visuals.widgets.noninteractive.fg_stroke = Stroke::new(1_f32, TEXT);
    visuals.widgets.inactive.bg_fill = RAISED;
    visuals.widgets.inactive.weak_bg_fill = RAISED;
    visuals.widgets.inactive.bg_stroke = Stroke::new(1_f32, BORDER);
    visuals.widgets.inactive.fg_stroke = Stroke::new(1_f32, TEXT);
    visuals.widgets.hovered.bg_fill = Color32::from_rgb(51, 65, 82);
    visuals.widgets.hovered.weak_bg_fill = Color32::from_rgb(51, 65, 82);
    visuals.widgets.hovered.bg_stroke = Stroke::new(1_f32, Color32::from_rgb(98, 117, 140));
    visuals.widgets.hovered.fg_stroke = Stroke::new(1_f32, TEXT);
    visuals.widgets.active.bg_fill = SELECTED;
    visuals.widgets.active.weak_bg_fill = SELECTED;
    visuals.widgets.active.bg_stroke = Stroke::new(1.5_f32, ACCENT);
    visuals.widgets.active.fg_stroke = Stroke::new(1_f32, ACCENT);
    visuals.selection.bg_fill = SELECTED;
    visuals.selection.stroke = Stroke::new(1_f32, ACCENT);
    for widget in [
        &mut visuals.widgets.inactive,
        &mut visuals.widgets.hovered,
        &mut visuals.widgets.active,
    ] {
        widget.rounding = Rounding::same(7.);
    }
    visuals.window_rounding = Rounding::same(14.);
    ctx.style_mut(|s| {
        s.spacing.item_spacing = Vec2::new(8., 7.);
        s.spacing.button_padding = Vec2::new(8., 3.);
        s.text_styles
            .insert(TextStyle::Body, FontId::proportional(14.));
        s.text_styles
            .insert(TextStyle::Button, FontId::proportional(13.));
        s.text_styles
            .insert(TextStyle::Small, FontId::proportional(11.));
        s.text_styles
            .insert(TextStyle::Heading, FontId::proportional(22.));
        s.visuals = visuals;
    });
}

pub fn artwork(id: &str) -> &'static [u8] {
    match id {
        "campaign" => include_bytes!("../assets/workflows/campaign.svg"),
        "video" => include_bytes!("../assets/workflows/video.svg"),
        "research" => include_bytes!("../assets/workflows/research.svg"),
        _ => include_bytes!("../assets/workflows/product.svg"),
    }
}
