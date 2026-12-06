"""Design tokens, CSS and HTML readouts for the emotion instrument UI.

Everything visual lives here so the palette, type scale and spacing are defined
once. app.py only composes: it calls these builders and injects the CSS.
"""
import html

# ── tokens ────────────────────────────────────────────────────────────────────
BG = "#0E1116"
SURFACE = "#141A21"
SURFACE_2 = "#1A222B"
BORDER = "#232C36"
BORDER_STRONG = "#33414D"
TEXT = "#E6EDF3"
HEADING = "#F8FAFC"
MUTED = "#8B98A5"
FAINT = "#828F9C"
ACCENT = "#5EEAD4"
GRID = "#1B242D"
MONO = "JetBrains Mono"
DANGER = "#F26D6D"

# one colour per emotion, tuned for a dark surface
EMO_COLORS = {
    "neutral": "#7D8B99",
    "anger": "#F26D6D",
    "happy": "#4ADE80",
    "sad": "#60A5FA",
    "fear": "#A78BFA",
    "surprise": "#FDE047",
    "disgust": "#BFA069",
    "contempt": "#F472B6",
    "sarcastic": "#22D3EE",
    "excited": "#FB923C",
    "sympathetic": "#93C5FD",
    "hopeful": "#86EFAC",
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;700&family=Noto+Naskh+Arabic:wght@400;600&display=swap');

:root{
  --bg:#0E1116; --surface:#141A21; --surface-2:#1A222B;
  --border:#232C36; --border-strong:#33414D;
  --text:#E6EDF3; --heading:#F8FAFC; --muted:#8B98A5; --faint:#828F9C;
  --accent:#5EEAD4; --accent-dim:rgba(94,234,212,.12); --accent-line:rgba(94,234,212,.38);
  --danger:#F26D6D;
  --r:4px; --r-lg:6px;
  --mono:'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,monospace;
  --sans:'Inter',system-ui,-apple-system,'Segoe UI',sans-serif;
  --urdu:'Noto Naskh Arabic','Jameel Noori Nastaleeq',var(--sans);
}

/* ── shell ─────────────────────────────────────────────────────────────────── */
html, body, [data-testid="stAppViewContainer"]{background:var(--bg) !important;}
[data-testid="stAppViewContainer"]{
  color:var(--text);
  font-family:var(--sans);
  background-image:
    linear-gradient(to right, rgba(255,255,255,.016) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(255,255,255,.016) 1px, transparent 1px);
  background-size:72px 72px;
}
[data-testid="stHeader"]{background:transparent !important;height:0;min-height:0;}
[data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"]{display:none !important;}
#MainMenu, footer{visibility:hidden;height:0;}
.block-container{padding:2.6rem 2.2rem 5rem;max-width:1240px;}
[data-testid="stVerticalBlock"]{gap:.85rem;}
[data-testid="stMarkdownContainer"] p{margin-bottom:0;}
[data-testid="stMarkdownContainer"] code{
  font-family:var(--mono);font-size:11.5px;background:var(--surface-2);
  color:var(--accent);border:1px solid var(--border);border-radius:3px;padding:1px 5px;
}

/* ── controls ──────────────────────────────────────────────────────────────── */
*:focus-visible{outline:2px solid var(--accent) !important;outline-offset:2px !important;}
[data-testid="stWidgetLabel"] p, .stSelectbox label p, .stSlider label p{
  font-family:var(--mono) !important;font-size:10px !important;font-weight:500;
  letter-spacing:.14em;text-transform:uppercase;color:var(--muted) !important;
}
div[data-baseweb="select"] > div{
  background:var(--surface-2) !important;border:1px solid var(--border-strong) !important;
  border-radius:var(--r) !important;min-height:42px;
}
div[data-baseweb="select"] div[data-testid="stSelectbox"] span,
div[data-baseweb="select"] > div *{font-family:var(--mono) !important;font-size:12.5px !important;color:var(--text) !important;}
div[data-baseweb="select"] > div:hover{border-color:var(--accent-line) !important;}
div[data-baseweb="popover"] ul[role="listbox"]{
  background:var(--surface-2) !important;border:1px solid var(--border-strong) !important;border-radius:var(--r) !important;
}
ul[role="listbox"] li{font-family:var(--mono) !important;font-size:12.5px !important;color:var(--text) !important;}
ul[role="listbox"] li:hover, ul[role="listbox"] li[aria-selected="true"]{background:var(--accent-dim) !important;}

.stButton > button, .stDownloadButton > button{
  font-family:var(--mono);font-size:11.5px;font-weight:500;letter-spacing:.1em;text-transform:uppercase;
  background:var(--surface-2);color:var(--text);border:1px solid var(--border-strong);
  border-radius:var(--r);min-height:44px;padding:0 20px;width:100%;
  transition:background .16s ease-out, border-color .16s ease-out, color .16s ease-out;
}
.stButton > button:hover, .stDownloadButton > button:hover{
  background:var(--accent-dim);border-color:var(--accent-line);color:var(--accent);
}
.stButton > button:active, .stDownloadButton > button:active{transform:translateY(1px);}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible{border-color:var(--accent);}
.stButton > button:disabled, .stDownloadButton > button:disabled{opacity:.35;cursor:not-allowed;}

[data-testid="stFileUploaderDropzone"]{
  background:var(--surface) !important;border:1px dashed var(--border-strong) !important;
  border-radius:var(--r-lg) !important;padding:1.7rem 1.2rem !important;min-height:132px;
  transition:border-color .16s ease-out, background .16s ease-out;
}
[data-testid="stFileUploaderDropzone"]:hover, [data-testid="stFileUploaderDropzone"]:focus-within{
  border-color:var(--accent-line) !important;background:var(--surface-2) !important;
}
[data-testid="stFileUploaderDropzone"] span, [data-testid="stFileUploaderDropzone"] small{
  font-family:var(--mono) !important;font-size:11.5px !important;color:var(--muted) !important;
}
[data-testid="stFileUploaderDropzone"] svg{fill:var(--accent) !important;color:var(--accent) !important;}
[data-testid="stFileUploaderDropzone"] button{
  font-family:var(--mono) !important;font-size:11px !important;letter-spacing:.1em;text-transform:uppercase;
  background:var(--surface-2) !important;color:var(--accent) !important;
  border:1px solid var(--accent-line) !important;border-radius:var(--r) !important;min-height:36px;
}
[data-testid="stFileUploaderFile"]{
  background:var(--surface) !important;border:1px solid var(--border) !important;
  border-radius:var(--r) !important;font-family:var(--mono) !important;font-size:12.5px !important;color:var(--text) !important;
}

.stProgress > div > div{background:var(--surface-2) !important;border-radius:2px;}
.stProgress > div > div > div{background:var(--accent) !important;border-radius:2px;}
[data-testid="stSpinner"] p, [data-testid="stSpinner"] div{font-family:var(--mono) !important;font-size:12.5px !important;color:var(--muted) !important;}

[data-testid="stAlert"]{
  font-family:var(--mono);font-size:12.5px;border-radius:var(--r);
  border:1px solid var(--border);border-left:2px solid var(--accent);background:var(--surface) !important;
}
[data-testid="stAlert"] p{font-family:var(--mono) !important;font-size:12.5px !important;}

[data-testid="stExpander"] details{
  background:var(--surface);border:1px solid var(--border) !important;border-radius:var(--r) !important;
}
[data-testid="stExpander"] summary{
  font-family:var(--mono);font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
}
[data-testid="stExpander"] summary:hover{color:var(--accent);}

[data-testid="stDataFrame"]{
  border:1px solid var(--border);border-radius:var(--r);overflow:hidden;
}
[data-testid="stImage"] img{border-radius:var(--r);border:1px solid var(--border);background:#fff;}
[data-testid="stImage"] [data-testid="stImageCaption"]{
  font-family:var(--mono);font-size:11.5px;line-height:1.5;color:var(--faint);
  text-align:left;padding-top:6px;
}
hr{border-color:var(--border) !important;margin:1.8rem 0 !important;}

/* ── hero ──────────────────────────────────────────────────────────────────── */
.mi-hero{
  display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2.5rem;align-items:end;
  padding-bottom:1.7rem;border-bottom:1px solid var(--border);
}
.mi-eyebrow{
  display:flex;align-items:center;gap:9px;font-family:var(--mono);font-size:10px;
  letter-spacing:.18em;text-transform:uppercase;color:var(--muted);
}
.mi-dot{width:6px;height:6px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px var(--accent-dim);flex:none;}
.mi-h1{
  font-family:var(--mono);font-weight:700;font-size:clamp(27px,4vw,42px);line-height:1.08;
  letter-spacing:-.025em;color:var(--heading);margin:.85rem 0 .75rem;
}
.mi-lead{margin:0;max-width:60ch;font-family:var(--sans);font-size:14.5px;line-height:1.65;color:var(--muted);}
.mi-chips{display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end;max-width:340px;}
.mi-chip{
  font-family:var(--mono);font-size:10px;letter-spacing:.07em;color:var(--muted);
  border:1px solid var(--border);border-radius:3px;background:var(--surface);padding:4px 8px;white-space:nowrap;
}
.mi-chip b{color:var(--text);font-weight:500;}

/* ── stat band ─────────────────────────────────────────────────────────────── */
.mi-band{
  display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;
  background:var(--border);border:1px solid var(--border);border-radius:var(--r);overflow:hidden;
  margin:1.6rem 0 .4rem;
}
.mi-cell{background:var(--surface);padding:13px 15px;min-width:0;}
.mi-cell-k{font-family:var(--mono);font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:var(--faint);}
.mi-cell-v{
  font-family:var(--mono);font-size:18px;font-weight:500;color:var(--heading);margin-top:6px;
  letter-spacing:-.01em;font-variant-numeric:tabular-nums;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;
}
.mi-cell--accent .mi-cell-v{color:var(--accent);}
.mi-cell-n{font-family:var(--sans);font-size:11.5px;color:var(--muted);margin-top:3px;}

/* ── section head ──────────────────────────────────────────────────────────── */
.mi-sec{
  display:flex;align-items:baseline;gap:10px;margin:2.4rem 0 1rem;
  padding-bottom:9px;border-bottom:1px solid var(--border);
}
.mi-sec-n{font-family:var(--mono);font-size:10px;letter-spacing:.12em;color:var(--accent);}
.mi-sec-t{font-family:var(--mono);font-size:12.5px;font-weight:500;letter-spacing:.15em;text-transform:uppercase;color:var(--text);}
.mi-sec-h{margin-left:auto;text-align:right;font-family:var(--sans);font-size:11.5px;color:var(--faint);}

/* ── panels ────────────────────────────────────────────────────────────────── */
.mi-panel{
  background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);
  padding:18px;height:100%;
}
.mi-panel-t{font-family:var(--mono);font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--text);}
.mi-panel-b{font-family:var(--sans);font-size:12.5px;line-height:1.65;color:var(--muted);margin:8px 0 0;}
.mi-empty{border:1px dashed var(--border-strong);border-radius:var(--r-lg);padding:18px;height:100%;background:var(--surface);}
.mi-steps{margin:12px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:9px;}
.mi-steps li{
  display:grid;grid-template-columns:22px minmax(0,1fr);gap:10px;align-items:start;
  font-family:var(--sans);font-size:12.5px;line-height:1.55;color:var(--muted);
}
.mi-steps .mi-n{
  font-family:var(--mono);font-size:10px;color:var(--accent);border:1px solid var(--accent-line);
  border-radius:2px;height:18px;display:flex;align-items:center;justify-content:center;
}
.mi-codes{display:flex;flex-wrap:wrap;gap:5px;margin-top:14px;}
.mi-codes code{
  font-family:var(--mono);font-size:10px;color:var(--accent);background:var(--surface-2);
  border:1px solid var(--border);border-radius:3px;padding:2px 6px;
}
.mi-codes .mi-opt{color:var(--faint);border-style:dashed;}

/* ── clip readout ──────────────────────────────────────────────────────────── */
.mi-readout{
  background:var(--surface);border:1px solid var(--border);border-radius:var(--r-lg);padding:16px;
}
.mi-readout-head{
  display:flex;align-items:baseline;justify-content:space-between;gap:14px;
  padding-bottom:10px;border-bottom:1px solid var(--border);margin-bottom:13px;
}
.mi-readout-t{font-family:var(--mono);font-size:12.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--text);}
.mi-readout-m{font-family:var(--mono);font-size:11.5px;color:var(--faint);text-align:right;}
.mi-bars-cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 30px;}
.mi-bars{display:flex;flex-direction:column;gap:3px;min-width:0;}
.mi-bar{
  display:grid;grid-template-columns:88px minmax(0,1fr) 50px;align-items:center;gap:10px;
  font-family:var(--mono);font-size:11.5px;color:var(--muted);padding:2px 0;
}
.mi-bar-l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.mi-bar-track{height:6px;background:var(--surface-2);border-radius:2px;overflow:hidden;}
.mi-bar-fill{display:block;height:100%;border-radius:2px;opacity:.5;min-width:2px;
  transition:width .22s ease-out;}
.mi-bar-v{text-align:right;color:var(--faint);font-variant-numeric:tabular-nums;}
.mi-bar--top{color:var(--heading);}
.mi-bar--top .mi-bar-fill{opacity:1;}
.mi-bar--top .mi-bar-v{color:var(--accent);}
.mi-note{font-family:var(--mono);font-size:10px;line-height:1.6;color:var(--faint);margin:12px 0 0;}
.mi-quote{
  margin:14px 0 0;padding:13px 15px;background:var(--surface-2);
  border-left:2px solid var(--accent-line);border-radius:0 var(--r) var(--r) 0;
  font-family:var(--urdu);font-size:15.5px;line-height:2.1;color:var(--text);
  direction:rtl;text-align:right;unicode-bidi:plaintext;
}

/* ── footer ────────────────────────────────────────────────────────────────── */
.mi-foot{
  display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;
  margin-top:3rem;padding-top:14px;border-top:1px solid var(--border);
  font-family:var(--mono);font-size:10px;line-height:1.7;color:var(--faint);
}

/* ── responsive ────────────────────────────────────────────────────────────── */
@media (max-width:760px){
  .block-container{padding:1.4rem 1rem 3rem;}
  .mi-hero{grid-template-columns:1fr;gap:16px;align-items:start;}
  .mi-chips{justify-content:flex-start;max-width:none;}
  .mi-band{grid-template-columns:repeat(2,minmax(0,1fr));}
  .mi-cell-v{font-size:16px;}
  .mi-sec-h{display:none;}
  .mi-bar{grid-template-columns:74px minmax(0,1fr) 44px;font-size:11.5px;}
  .mi-bars-cols{grid-template-columns:1fr;gap:3px;}
  .mi-h1{letter-spacing:-.02em;}
  [data-testid="stHorizontalBlock"]{flex-direction:column !important;gap:.75rem !important;}
  [data-testid="column"]{width:100% !important;flex:1 1 auto !important;min-width:0 !important;}
}
@media (prefers-reduced-motion:reduce){
  *{transition:none !important;animation:none !important;}
}
"""


def inject(st):
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def _e(value):
    return html.escape(str(value))


# ── HTML builders ─────────────────────────────────────────────────────────────
def hero(eyebrow, headline, lead, chips):
    chips_html = "".join(f'<span class="mi-chip">{c}</span>' for c in chips)
    return (
        '<div class="mi-hero"><div>'
        f'<div class="mi-eyebrow"><span class="mi-dot"></span>{_e(eyebrow)}</div>'
        f'<h1 class="mi-h1">{_e(headline)}</h1>'
        f'<p class="mi-lead">{_e(lead)}</p>'
        '</div>'
        f'<div class="mi-chips">{chips_html}</div>'
        '</div>'
    )


def band(cells):
    """cells: list of (key, value, note, accent?)"""
    out = []
    for cell in cells:
        key, value, note = cell[0], cell[1], cell[2]
        accent = " mi-cell--accent" if len(cell) > 3 and cell[3] else ""
        out.append(
            f'<div class="mi-cell{accent}">'
            f'<div class="mi-cell-k">{_e(key)}</div>'
            f'<div class="mi-cell-v">{_e(value)}</div>'
            f'<div class="mi-cell-n">{_e(note)}</div>'
            '</div>'
        )
    return f'<div class="mi-band">{"".join(out)}</div>'


def section(num, title, hint=""):
    hint_html = f'<div class="mi-sec-h">{_e(hint)}</div>' if hint else ""
    return (
        f'<div class="mi-sec"><span class="mi-sec-n">{_e(num)}</span>'
        f'<span class="mi-sec-t">{_e(title)}</span>{hint_html}</div>'
    )


def empty_state(title, body, steps, codes, optional=()):
    steps_html = "".join(
        f'<li><span class="mi-n">{i:02d}</span><span>{_e(text)}</span></li>'
        for i, text in enumerate(steps, 1)
    )
    codes_html = "".join(f"<code>{_e(c)}</code>" for c in codes)
    codes_html += "".join(f'<code class="mi-opt">{_e(c)}</code>' for c in optional)
    return (
        '<div class="mi-empty">'
        f'<div class="mi-panel-t">{_e(title)}</div>'
        f'<p class="mi-panel-b">{_e(body)}</p>'
        f'<ul class="mi-steps">{steps_html}</ul>'
        f'<div class="mi-codes">{codes_html}</div>'
        '</div>'
    )


def panel(title, body):
    return f'<div class="mi-panel"><div class="mi-panel-t">{_e(title)}</div><p class="mi-panel-b">{_e(body)}</p></div>'


def error_panel(title, detail, hint=""):
    hint_html = f'<p class="mi-panel-b">{_e(hint)}</p>' if hint else ""
    return (
        '<div class="mi-panel" style="border-left:2px solid var(--danger);">'
        f'<div class="mi-panel-t" style="color:var(--danger);">{_e(title)}</div>'
        f'<p class="mi-panel-b">{_e(detail)}</p>{hint_html}</div>'
    )


def readout(meta_left, meta_right, probs, transcript):
    """probs: list of (label, probability) ranked strongest first."""
    top = probs[0][1] if probs else 1.0

    def row(rank, label, p):
        width = (p / top * 100) if top > 0 else 0
        cls = "mi-bar mi-bar--top" if rank == 0 else "mi-bar"
        return (
            f'<div class="{cls}"><span class="mi-bar-l">{_e(label)}</span>'
            f'<span class="mi-bar-track"><span class="mi-bar-fill" '
            f'style="width:{width:.1f}%;background:{EMO_COLORS.get(label, ACCENT)};"></span></span>'
            f'<span class="mi-bar-v">{p:.3f}</span></div>'
        )

    half = (len(probs) + 1) // 2
    groups = "".join(
        f'<div class="mi-bars">{"".join(row(i, label, p) for i, (label, p) in enumerate(chunk, offset))}</div>'
        for chunk, offset in ((probs[:half], 0), (probs[half:], half))
    )
    quote = f'<blockquote class="mi-quote" lang="ur">{_e(transcript)}</blockquote>' if transcript else ""
    return (
        '<div class="mi-readout">'
        f'<div class="mi-readout-head"><span class="mi-readout-t">{_e(meta_left)}</span>'
        f'<span class="mi-readout-m">{_e(meta_right)}</span></div>'
        f'<div class="mi-bars-cols">{groups}</div>'
        f'<p class="mi-note">Ranked strongest first · bars scaled to the top label (P = {top:.3f}). '
        'Values are softmax probabilities, not calibrated frequencies.</p>'
        f'{quote}'
        '</div>'
    )


def footer(left, right):
    return f'<div class="mi-foot"><span>{_e(left)}</span><span>{_e(right)}</span></div>'


# ── chart theme ───────────────────────────────────────────────────────────────
def style_chart(chart, height):
    import altair as alt

    axis = alt.Axis(
        labelColor=MUTED, titleColor=FAINT, gridColor=GRID, domainColor=BORDER,
        tickColor=BORDER, labelFont=MONO, titleFont=MONO,
        labelFontSize=10, titleFontSize=10, titlePadding=10,
        labelPadding=6, gridDash=[2, 4],
    )
    return (
        chart.properties(height=height)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axisX(axis)
        .configure_axisY(axis)
        .configure_legend(
            labelColor=MUTED, titleColor=FAINT, labelFont=MONO, titleFont=MONO,
            labelFontSize=10, titleFontSize=10, symbolSize=70, symbolStrokeWidth=0,
            labelLimit=160, padding=10, offset=12,
        )
    )
