//! Omarchy live theme reader and contrast-aware color utilities for ArtCraft apps.
//!
//! Reads ~/.local/state/omarchy/current/theme/colors.toml (respecting XDG_STATE_HOME)
//! and watches ~/.local/state/omarchy/current/theme.generation plus colors.toml on a
//! lightweight background thread. Because Omarchy replaces the theme/ directory during
//! theme switches, polling by path avoids stale directory watches.
//!
//! Set ARTCRAFT_OMARCHY_THEME=0 to disable Omarchy theme overrides and fall back to the
//! app's built-in light/dark palettes.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{OnceLock, RwLock};
use std::time::Duration;

use egui::Color32;

/// Parsed Omarchy color palette from colors.toml.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct OmarchyPalette {
    pub mode_dark: bool,
    pub background: Color32,
    pub dark_background: Color32,
    pub darker_background: Color32,
    pub lighter_background: Color32,
    pub foreground: Color32,
    pub dark_foreground: Color32,
    pub light_foreground: Color32,
    pub bright_foreground: Color32,
    pub accent: Color32,
    pub selection: Color32,
    pub muted: Color32,
    pub red: Color32,
    pub yellow: Color32,
    pub orange: Color32,
    pub green: Color32,
    pub cyan: Color32,
    pub blue: Color32,
    pub magenta: Color32,
    pub bright_red: Color32,
    pub bright_yellow: Color32,
    pub bright_green: Color32,
    pub bright_cyan: Color32,
    pub bright_blue: Color32,
    pub bright_magenta: Color32,
}

#[derive(Default)]
struct OmarchyState {
    fingerprint: String,
    palette: Option<OmarchyPalette>,
}

static STATE: OnceLock<RwLock<OmarchyState>> = OnceLock::new();
static REVISION: AtomicU64 = AtomicU64::new(0);
static WATCHER_STARTED: AtomicBool = AtomicBool::new(false);

fn disabled() -> bool {
    if cfg!(test) {
        return true;
    }
    matches!(
        std::env::var("ARTCRAFT_OMARCHY_THEME").ok().as_deref(),
        Some("0" | "false" | "off" | "no")
    )
}

fn omarchy_current_dir() -> Option<PathBuf> {
    if let Ok(xdg) = std::env::var("XDG_STATE_HOME") {
        let trimmed = xdg.trim();
        if !trimmed.is_empty() {
            return Some(PathBuf::from(trimmed).join("omarchy/current"));
        }
    }
    let home = std::env::var("HOME").ok()?;
    if home.trim().is_empty() {
        return None;
    }
    Some(PathBuf::from(home).join(".local/state/omarchy/current"))
}

fn read_snapshot() -> (String, Option<OmarchyPalette>) {
    if disabled() {
        return (String::from("disabled"), None);
    }
    let Some(dir) = omarchy_current_dir() else {
        return (String::from("no-home"), None);
    };
    let generation = std::fs::read_to_string(dir.join("theme.generation")).unwrap_or_default();
    let colors_path = dir.join("theme/colors.toml");
    let Ok(toml_text) = std::fs::read_to_string(&colors_path) else {
        return (format!("missing|{}", generation.trim()), None);
    };
    let palette = parse_colors_toml(&toml_text);
    let fingerprint = format!("{}|{}", generation.trim(), toml_text);
    (fingerprint, palette)
}

fn state_lock() -> &'static RwLock<OmarchyState> {
    STATE.get_or_init(|| {
        let (fingerprint, palette) = read_snapshot();
        REVISION.store(1, Ordering::Release);
        RwLock::new(OmarchyState { fingerprint, palette })
    })
}

/// Returns the currently loaded Omarchy palette, or None if unavailable/disabled.
pub fn current() -> Option<OmarchyPalette> {
    if disabled() {
        return None;
    }
    state_lock().read().ok().and_then(|s| s.palette)
}

/// Monotonically increasing revision counter; increments whenever Omarchy's theme changes.
pub fn revision() -> u64 {
    if disabled() {
        return 0;
    }
    let _ = state_lock();
    REVISION.load(Ordering::Acquire)
}

/// Starts a single background watcher thread that polls theme.generation and colors.toml
/// and invokes on_change (e.g. ctx.request_repaint()) whenever the theme updates.
pub fn start_watcher(on_change: impl Fn() + Send + 'static) {
    if disabled() {
        return;
    }
    let _ = state_lock();
    if WATCHER_STARTED.swap(true, Ordering::AcqRel) {
        return;
    }
    let _ = std::thread::Builder::new()
        .name("omarchy-theme-watch".into())
        .spawn(move || loop {
            std::thread::sleep(Duration::from_millis(400));
            let (fp, palette) = read_snapshot();
            let changed = {
                let Ok(mut guard) = state_lock().write() else {
                    continue;
                };
                if guard.fingerprint != fp {
                    guard.fingerprint = fp;
                    guard.palette = palette;
                    true
                } else {
                    false
                }
            };
            if changed {
                REVISION.fetch_add(1, Ordering::AcqRel);
                on_change();
            }
        });
}

fn parse_hex_color(raw: &str) -> Option<Color32> {
    let s = raw.trim().trim_start_matches('#');
    if s.len() == 6 || s.len() == 8 {
        let r = u8::from_str_radix(&s[0..2], 16).ok()?;
        let g = u8::from_str_radix(&s[2..4], 16).ok()?;
        let b = u8::from_str_radix(&s[4..6], 16).ok()?;
        Some(Color32::from_rgb(r, g, b))
    } else {
        None
    }
}

pub fn parse_colors_toml(text: &str) -> Option<OmarchyPalette> {
    let mut map: HashMap<String, String> = HashMap::new();
    for line in text.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') || line.starts_with('[') {
            continue;
        }
        let Some((k, rest)) = line.split_once('=') else {
            continue;
        };
        let key = k.trim().to_ascii_lowercase();
        let val = rest.trim();
        let unquoted = if let Some(after_open) = val.strip_prefix('"') {
            after_open.split('"').next().unwrap_or("")
        } else if let Some(after_open) = val.strip_prefix('\'') {
            after_open.split('\'').next().unwrap_or("")
        } else {
            val.split('#').next().unwrap_or("").trim()
        };
        map.insert(key, unquoted.trim().to_string());
    }

    let get = |k: &str| map.get(k).and_then(|v| parse_hex_color(v));

    let background = get("background")?;
    let foreground = get("foreground")?;
    let accent = get("accent").or_else(|| get("blue"))?;

    let mode_dark = match map.get("mode").map(|s| s.to_ascii_lowercase()).as_deref() {
        Some("dark") => true,
        Some("light") => false,
        _ => relative_luminance(background) < 0.22,
    };

    let dark_background = get("dark_background").unwrap_or_else(|| {
        if mode_dark {
            mix(background, Color32::BLACK, 0.22)
        } else {
            mix(background, foreground, 0.05)
        }
    });
    let darker_background = get("darker_background").unwrap_or_else(|| {
        if mode_dark {
            mix(background, Color32::BLACK, 0.42)
        } else {
            mix(background, foreground, 0.10)
        }
    });
    let lighter_background = get("lighter_background").unwrap_or_else(|| {
        if mode_dark {
            mix(background, foreground, 0.10)
        } else {
            mix(background, foreground, 0.08)
        }
    });

    let dark_foreground = get("dark_foreground").unwrap_or_else(|| mix(foreground, background, 0.30));
    let light_foreground = get("light_foreground").unwrap_or_else(|| mix(foreground, background, 0.15));
    let bright_foreground = get("bright_foreground").unwrap_or(foreground);
    let selection = get("selection").unwrap_or_else(|| mix(background, accent, 0.28));
    let muted = get("muted").unwrap_or_else(|| mix(foreground, background, 0.42));

    let red = get("red").unwrap_or(Color32::from_rgb(0xD1, 0x3B, 0x3B));
    let yellow = get("yellow").unwrap_or(Color32::from_rgb(0xE0, 0xA8, 0x2E));
    let orange = get("orange").unwrap_or(Color32::from_rgb(0xE0, 0x7B, 0x1F));
    let green = get("green").unwrap_or(Color32::from_rgb(0x2E, 0x8B, 0x57));
    let cyan = get("cyan").unwrap_or(Color32::from_rgb(0x16, 0x8A, 0x8A));
    let blue = get("blue").unwrap_or(accent);
    let magenta = get("magenta").unwrap_or(Color32::from_rgb(0xA8, 0x55, 0xB8));

    let bright_red = get("bright_red").unwrap_or(red);
    let bright_yellow = get("bright_yellow").unwrap_or(yellow);
    let bright_green = get("bright_green").unwrap_or(green);
    let bright_cyan = get("bright_cyan").unwrap_or(cyan);
    let bright_blue = get("bright_blue").unwrap_or(blue);
    let bright_magenta = get("bright_magenta").unwrap_or(magenta);

    Some(OmarchyPalette {
        mode_dark,
        background,
        dark_background,
        darker_background,
        lighter_background,
        foreground,
        dark_foreground,
        light_foreground,
        bright_foreground,
        accent,
        selection,
        muted,
        red,
        yellow,
        orange,
        green,
        cyan,
        blue,
        magenta,
        bright_red,
        bright_yellow,
        bright_green,
        bright_cyan,
        bright_blue,
        bright_magenta,
    })
}

/// Linearly blends a toward b by t in 0.0..=1.0.
pub fn mix(a: Color32, b: Color32, t: f32) -> Color32 {
    let t = t.clamp(0.0, 1.0);
    let lerp = |x: u8, y: u8| -> u8 { ((x as f32) * (1.0 - t) + (y as f32) * t).round().clamp(0.0, 255.0) as u8 };
    Color32::from_rgb(lerp(a.r(), b.r()), lerp(a.g(), b.g()), lerp(a.b(), b.b()))
}

pub fn with_alpha(c: Color32, alpha: u8) -> Color32 {
    Color32::from_rgba_unmultiplied(c.r(), c.g(), c.b(), alpha)
}

pub fn relative_luminance(c: Color32) -> f32 {
    let lin = |ch: u8| {
        let v = f32::from(ch) / 255.0;
        if v <= 0.040_45 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }
    };
    0.2126 * lin(c.r()) + 0.7152 * lin(c.g()) + 0.0722 * lin(c.b())
}

pub fn contrast_ratio(a: Color32, b: Color32) -> f32 {
    let (la, lb) = (relative_luminance(a), relative_luminance(b));
    (la.max(lb) + 0.05) / (la.min(lb) + 0.05)
}

/// Adjusts fg toward white or black until contrast_ratio(result, bg) >= min_ratio.
pub fn ensure_contrast(fg: Color32, bg: Color32, min_ratio: f32) -> Color32 {
    if contrast_ratio(fg, bg) >= min_ratio {
        return fg;
    }
    let target = if contrast_ratio(Color32::WHITE, bg) >= contrast_ratio(Color32::BLACK, bg) {
        Color32::WHITE
    } else {
        Color32::BLACK
    };
    for step in 1..=20 {
        let candidate = mix(fg, target, step as f32 / 20.0);
        if contrast_ratio(candidate, bg) >= min_ratio {
            return candidate;
        }
    }
    target
}

/// Picks readable dark or light foreground ink for text/icons drawn on bg.
pub fn on_color(bg: Color32, dark_ink: Color32, light_ink: Color32) -> Color32 {
    let c_dark = contrast_ratio(dark_ink, bg);
    let c_light = contrast_ratio(light_ink, bg);
    if c_dark >= c_light {
        ensure_contrast(dark_ink, bg, 4.5)
    } else {
        ensure_contrast(light_ink, bg, 4.5)
    }
}

/// Darkens a surface color if needed so white text has at least min_ratio contrast on it.
pub fn ensure_dark_surface_for_white(bg: Color32, min_ratio: f32) -> Color32 {
    if contrast_ratio(Color32::WHITE, bg) >= min_ratio {
        return bg;
    }
    for step in 1..=20 {
        let candidate = mix(bg, Color32::BLACK, step as f32 / 20.0);
        if contrast_ratio(Color32::WHITE, candidate) >= min_ratio {
            return candidate;
        }
    }
    Color32::from_rgb(0x18, 0x18, 0x18)
}
