# Studio visual language — 1.22.0

The desktop and browser now share a graphite studio palette, locally bundled
Noto Sans interface type, mint action/selection accents and the same four workflow
illustrations. White paper, template artwork and rendered media keep their own
colours. The desktop export dialog uses the same action palette and simpler labels.
This is a refinement of the working studio, not a new document format.

## Research translated into decisions

The aesthetic-usability effect concerns perceived ease of use; an attractive
interface can also hide problems in testing. Our acceptance checks therefore
include actual navigation, draft preservation, editing, saving and exports in
addition to visual review. [Nielsen Norman Group](https://www.nngroup.com/articles/aesthetic-usability-effect/),
[Laws of UX](https://lawsofux.com/aesthetic-usability-effect/).

| Principle | Application |
| --- | --- |
| Clear hierarchy | One Home question, four illustrated tasks, a separate current-project area, distinct heading/body/supporting type |
| Consistency | Shared fonts, artwork, palette, control corners and selection treatment across desktop, design, Research, Film and Mockups |
| Visual ergonomics | Readable foregrounds, quieter borders, larger browser supporting text, bounded panel scrolling and editable white paper against a darker stage |
| Predictable interaction | Existing task routes and explicit Apply/Save actions retained; navigation does not replace the current document |
| Restrained motion | Brief browser artwork hover response, no perpetual animation; reduced-motion preference disables transitions |
| Visible state | Selected navigation has a filled surface and edge marker; keyboard focus has a separate outline; disabled actions remain visibly disabled |

These are our design decisions informed by the supplied research. They do not
establish improved task-completion times or a preference for dark interfaces.
No imitation operating-system traffic lights, unsupported gestures or decorative
controls are added.

## Palette and implementation

| Role | Colour |
| --- | --- |
| Workspace | `#171e27` |
| Panel | `#1c242e` |
| Raised control | `#252f3b` |
| Border | `#3b4859` |
| Main text | `#edf2f7` |
| Supporting text | `#afbccb` |
| Action/focus accent | `#94e2ca` |
| Selected surface | `#244d46` |

`src/studio_theme.rs` owns native chrome styling; `web/studio-theme.css` applies
the matching browser language after workspace styles. Workflow SVGs are shared
assets under `assets/workflows`. Browser UI fonts and illustrations are served
from the local executable with the existing Host/Origin checks. There are no
remote font/CDN requests. Fonts keep their existing OFL licence.

Native UI fonts are registered before Home renders, avoiding a font change when
the first design canvas opens. Layout remains responsive and scrollable; desktop
and browser retain their existing tool and playback differences.

## Verification and boundaries

The release engine suite passes 108 checks. Browser acceptance checks rendered
contrast samples in Home and inspector states, visible keyboard focus, local asset
loading, reduced motion, 700 px layout and the existing edit/save/reopen workflow.
Research checks preserve cited notes, captions and portable media. Native window
proofs cover Home, Research and editing at 1280×900 and 1024×680.

Contrast sampling is a targeted check, not a complete accessibility certification.
Gradient surfaces and artwork also receive visual review. Generated fixture proofs
and reports remain in ignored `qa/` folders and CI artifacts. Existing production
exports, document colours, generation defaults and hosting boundaries are retained.
