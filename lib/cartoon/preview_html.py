"""Write a self-contained HTML timeline scrubber with stick staging (no film)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_timeline_preview(
    timeline: dict[str, Any],
    out_path: Path,
    placement: dict[str, Any] | None = None,
    lipsync: dict[str, Any] | None = None,
) -> None:
    data = json.dumps(timeline, ensure_ascii=False)
    place = json.dumps(placement or {}, ensure_ascii=False)
    lips = json.dumps(lipsync or {}, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Cartoon timeline preview</title>
<style>
  :root {{ --bg:#141210; --ink:#f2efe8; --accent:#e8a87c; --mute:#8a8278; --bar:#2a2622; --sand:#3d3429; --sky:#2a3340; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font:14px/1.4 "Segoe UI", ui-sans-serif, system-ui, sans-serif; background:var(--bg); color:var(--ink); }}
  header {{ padding:16px 20px; border-bottom:1px solid #333; display:flex; justify-content:space-between; gap:12px; align-items:flex-end; }}
  h1 {{ margin:0 0 4px; font-size:18px; font-weight:600; }}
  .meta {{ color:var(--mute); font-size:12px; }}
  main {{ display:grid; grid-template-columns: 260px 1fr; min-height: calc(100vh - 72px); }}
  aside {{ border-right:1px solid #333; padding:12px; overflow:auto; max-height: calc(100vh - 72px); }}
  .beat {{ padding:8px 10px; margin:0 0 6px; border-radius:6px; background:var(--bar); cursor:pointer; border-left:3px solid transparent; }}
  .beat.active {{ outline:1px solid var(--accent); border-left-color: var(--accent); }}
  .beat .id {{ font-weight:600; font-size:13px; }}
  .beat .see {{ color:var(--mute); font-size:11px; margin-top:2px; }}
  section {{ padding:16px 20px; }}
  .scrub {{ display:flex; gap:10px; align-items:center; margin-bottom:12px; flex-wrap:wrap; }}
  input[type=range] {{ flex:1; min-width:180px; }}
  .stage-wrap {{ position:relative; }}
  .stage {{ position:relative; height:320px; background:linear-gradient(var(--sky) 0 68%, var(--sand) 68%); border-radius:10px; overflow:hidden; border:1px solid #333; }}
  .plate-tag {{ position:absolute; left:12px; top:10px; font-size:11px; color:var(--mute); background:rgba(0,0,0,.35); padding:2px 8px; border-radius:999px; z-index:5; }}
  .expr-tag {{ position:absolute; right:12px; top:10px; font-size:11px; color:var(--accent); background:rgba(0,0,0,.35); padding:2px 8px; border-radius:999px; z-index:5; }}
  .mouth-tag {{ position:absolute; right:12px; top:34px; font-size:11px; color:#9fd3c7; background:rgba(0,0,0,.35); padding:2px 8px; border-radius:999px; z-index:5; }}
  .prop-tag {{ position:absolute; right:12px; bottom:10px; font-size:11px; color:#f0c27a; background:rgba(0,0,0,.35); padding:2px 8px; border-radius:999px; z-index:5; }}
  .twos-tag {{ position:absolute; left:12px; bottom:10px; font-size:11px; color:var(--mute); z-index:5; }}
  .actor .mouth {{ position:absolute; left:10px; width:12px; top:18px; height:3px; border-radius:2px; background:#2a1f16; }}
  .ground {{ position:absolute; left:8%; right:8%; bottom:18%; height:2px; background:rgba(255,255,255,.12); }}
  .actor {{ position:absolute; width:56px; height:90px; transform-origin: 50% 100%; transition: none; }}
  .actor .body {{ position:absolute; left:14px; top:28px; width:28px; height:42px; border-radius:12px; background:#e8a87c; }}
  .actor .head {{ position:absolute; left:12px; top:4px; width:32px; height:32px; border-radius:50%; background:#f0c9a0; border:2px solid #5a3a1a; }}
  .actor.secondary .body {{ background:#7eb8c9; }}
  .actor.secondary .head {{ background:#b8dde8; }}
  .actor .lid {{ position:absolute; left:4px; right:4px; top:10px; height:6px; background:#2a1f16; border-radius:2px; transform-origin:50% 0; }}
  .prop {{ position:absolute; width:48px; height:64px; transform-origin:50% 90%; }}
  .prop .shape {{ width:100%; height:100%; border-radius:10px 10px 6px 6px; background:linear-gradient(180deg,#f0c27a,#c9843e); border:2px solid #5a3a1a; }}
  .shadow {{ position:absolute; left:10%; right:10%; bottom:-6px; height:10px; border-radius:50%; background:rgba(0,0,0,.35); filter:blur(2px); }}
  .flash {{ position:absolute; inset:0; background:rgba(255,236,200,.5); opacity:0; pointer-events:none; z-index:8; }}
  .wipe {{ position:absolute; inset:0; background:#0e0c0a; transform-origin:left center; z-index:9; pointer-events:none; }}
  .caption {{ position:absolute; left:50%; bottom:28px; transform:translateX(-50%); padding:8px 14px; border-radius:8px; background:rgba(20,18,16,.82); font-weight:600; font-size:15px; opacity:0; z-index:10; white-space:nowrap; max-width:90%; overflow:hidden; text-overflow:ellipsis; }}
  .hud {{ margin-top:12px; display:grid; grid-template-columns: 1fr 1fr; gap:12px; }}
  .panel {{ background:var(--bar); border-radius:8px; padding:10px 12px; font-family: ui-monospace, Consolas, monospace; font-size:12px; min-height:88px; }}
  .panel h3 {{ margin:0 0 6px; font:600 12px/1.2 ui-sans-serif, system-ui; color:var(--accent); }}
  .panel li {{ margin:2px 0; color:#ddd; }}
  .rail {{ margin-top:12px; height:28px; background:#1c1916; border-radius:6px; position:relative; overflow:hidden; }}
  .rail .seg {{ position:absolute; top:0; bottom:0; opacity:.85; }}
  .rail .playhead {{ position:absolute; top:0; bottom:0; width:2px; background:#fff; z-index:2; }}
  .warn {{ color:var(--accent); font-size:12px; margin-top:10px; }}
  button {{ background:#3a342e; color:var(--ink); border:1px solid #555; border-radius:6px; padding:6px 12px; cursor:pointer; }}
  button:hover {{ border-color:var(--accent); }}
</style>
</head>
<body>
<header>
  <div>
    <h1>Cartoon timeline preview</h1>
    <div class="meta">Stick staging scrubber · film_regen_allowed: false · no Remotion render</div>
  </div>
  <div class="meta" id="lookHint"></div>
</header>
<main>
  <aside id="beats"></aside>
  <section>
    <div class="scrub">
      <button id="play" type="button">Play</button>
      <button id="prev" type="button">-12f</button>
      <button id="next" type="button">+12f</button>
      <input id="frame" type="range" min="0" max="100" value="0"/>
      <span id="label">0f</span>
    </div>
    <div class="stage-wrap">
      <div class="stage" id="stage">
        <div class="plate-tag" id="plateTag">plate</div>
        <div class="expr-tag" id="exprTag">expr</div>
        <div class="mouth-tag" id="mouthTag">mouth</div>
        <div class="prop-tag" id="propTag">prop idle</div>
        <div class="twos-tag" id="twosTag">twos</div>
        <div class="ground"></div>
        <div class="actor" id="hero" style="left:28%; bottom:20%;">
          <div class="shadow"></div>
          <div class="body"></div>
          <div class="head"><div class="lid" id="lid"></div><div class="mouth" id="mouth"></div></div>
        </div>
        <div class="actor secondary" id="buddy" style="left:42%; bottom:20%;">
          <div class="shadow"></div>
          <div class="body"></div>
          <div class="head"></div>
        </div>
        <div class="prop" id="prop" style="left:62%; bottom:22%;">
          <div class="shadow"></div>
          <div class="shape"></div>
        </div>
        <div class="flash" id="flash"></div>
        <div class="wipe" id="wipe" style="transform:scaleX(0)"></div>
        <div class="caption" id="caption"></div>
      </div>
    </div>
    <div class="rail" id="rail"></div>
    <div class="hud">
      <div class="panel"><h3>Active actions</h3><ul id="actions"></ul></div>
      <div class="panel"><h3>Beat</h3><div id="beatMeta"></div></div>
    </div>
    <p class="warn">Schematic only. Real plates/cast come from Remotion after film-regen-gate.</p>
  </section>
</main>
<script>
const DATA = {data};
const PLACEMENT = {place};
const LIPSYNC = {lips};
const fps = DATA.fps || 30;
const beats = DATA.beats || [];
const duration = DATA.duration_frames || (beats.length ? beats[beats.length-1].from + beats[beats.length-1].dur : 0);
const look = (DATA.look_still && DATA.look_still.frame) || 0;
document.getElementById('lookHint').textContent = 'look_still @ ' + look + 'f';
const placeById = {{}};
(PLACEMENT.beats || []).forEach(p => {{ placeById[p.beat_id] = p; }});

function mouthAt(frame) {{
  const blocks = LIPSYNC.beats || [];
  for (const b of blocks) {{
    const base = b.from || 0;
    for (const c of (b.cues || [])) {{
      const start = base + (c.at || 0);
      const end = start + Math.max(1, c.dur || 1);
      if (frame >= start && frame < end) return c.mouth || 'closed';
    }}
  }}
  return 'closed';
}}
function propStateFromActions(actions, local, beat) {{
  let state = 'idle';
  const list = (beat && beat.actions) || [];
  for (const a of list) {{
    if (local < a.at) break;
    if (a.kind === 'impact' && local < a.at + 3) return 'impact';
    if (a.pose === 'fail_wind' || a.pose === 'windup') state = 'armed';
    if (a.pose === 'fall') state = (local < a.at + Math.max(1,a.dur||1)) ? 'airborne' : 'settled';
    if (a.pose === 'lock' || a.pose === 'stick') state = 'locked';
    if (a.pose === 'wag_ok') state = 'idle';
  }}
  return state;
}}

const colors = ['#5b8c5a','#c9843e','#7eb8c9','#c97b84','#9b8cbf','#d4a574','#6a9bc3','#a67c52'];
const rail = document.getElementById('rail');
beats.forEach((b, i) => {{
  const seg = document.createElement('div');
  seg.className = 'seg';
  seg.style.left = (b.from / duration * 100) + '%';
  seg.style.width = (b.dur / duration * 100) + '%';
  seg.style.background = colors[i % colors.length];
  seg.title = b.id;
  rail.appendChild(seg);
}});
const playhead = document.createElement('div');
playhead.className = 'playhead';
rail.appendChild(playhead);

const frameEl = document.getElementById('frame');
frameEl.max = Math.max(0, duration - 1);
const beatsEl = document.getElementById('beats');
beats.forEach((b, i) => {{
  const d = document.createElement('div');
  d.className = 'beat';
  d.innerHTML = '<div class="id">'+b.id+'</div><div class="see">'+(b.interaction||'')+' · '+(b.cam||'')+' · '+(b.see||'')+'</div>';
  d.onclick = () => {{ frameEl.value = b.from; render(); }};
  beatsEl.appendChild(d);
}});

function beatAt(frame) {{
  return beats.find(b => frame >= b.from && frame < b.from + b.dur);
}}
function activeActions(beat, local) {{
  if (!beat || !beat.actions) return [];
  return beat.actions.filter(a => local >= a.at && local < a.at + Math.max(a.dur, 1));
}}
function oddDrop(local, from, steps, stepFrames, unit) {{
  if (local < from) return 0;
  let y = 0, t = from;
  for (let i = 0; i < steps; i++) {{
    const odd = 2 * i + 1;
    if (local < t + stepFrames) {{
      const p = (local - t) / stepFrames;
      return y + odd * unit * Math.max(0, Math.min(1, p));
    }}
    y += odd * unit; t += stepFrames;
  }}
  return y;
}}

function render() {{
  const frame = Number(frameEl.value);
  document.getElementById('label').textContent = frame + 'f / ' + (frame/fps).toFixed(2) + 's';
  playhead.style.left = (frame / Math.max(duration-1,1) * 100) + '%';
  const beat = beatAt(frame);
  document.querySelectorAll('.beat').forEach((el, i) => {{
    el.classList.toggle('active', !!(beat && beats[i] && beats[i].id === beat.id));
  }});
  const local = beat ? frame - beat.from : 0;
  const actions = activeActions(beat, local);
  document.getElementById('plateTag').textContent = (beat && (beat.plate || beat.ground)) || 'default';
  document.getElementById('beatMeta').innerHTML = beat
    ? ('<div><b>'+beat.id+'</b></div><div>'+ (beat.interaction||'') +' / cam '+ (beat.cam||'') +'</div><div>hero: '+ (beat.hero||'') +'</div><div>'+ (beat.see||'') +'</div>')
    : '(gap)';

  const hero = document.getElementById('hero');
  const buddy = document.getElementById('buddy');
  const prop = document.getElementById('prop');
  const lid = document.getElementById('lid');
  let heroY = 0, heroRot = 0, heroScaleY = 1, buddyX = 0, propY = 0, propRot = 0, propLift = 0;
  const place = beat ? placeById[beat.id] : null;
  const facing = place ? place.facing : 'camera';
  const scale = place ? (place.scale || 1) : 1;
  const flip = facing === 'left' ? -1 : 1;
  if (place && place.hero_xy) {{
    hero.style.left = (place.hero_xy[0] * 100) + '%';
    hero.style.bottom = ((1 - place.hero_xy[1]) * 55 + 12) + '%';
  }}
  if (place && place.buddy_xy) {{
    buddy.style.left = (place.buddy_xy[0] * 100) + '%';
  }}
  if (place && place.prop_xy) {{
    prop.style.left = (place.prop_xy[0] * 100) + '%';
    prop.style.bottom = ((1 - place.prop_xy[1]) * 55 + 14) + '%';
  }}
  const twosFrame = Math.floor(frame / 2) * 2;
  document.getElementById('twosTag').textContent = 'onTwos ' + twosFrame + 'f · facing ' + facing;

  const fall = beat && (beat.actions||[]).find(a => a.pose === 'fall');
  if (fall && local >= fall.at) {{
    propY = oddDrop(local, fall.at, 5, Math.max(2, Math.floor(fall.dur/5)), 10);
    propRot = Math.min(55, (local - fall.at) / Math.max(fall.dur,1) * 55);
    propLift = 0.6;
  }}
  const wag = beat && (beat.actions||[]).find(a => a.pose === 'wag_ok');
  if (wag && local >= wag.at && local < wag.at + wag.dur) {{
    propRot = Math.sin((local - wag.at) / 4) * 14;
  }}
  const sneeze = actions.find(a => a.pose === 'sneeze' || a.pose === 'sneeze_wind');
  let expr = 'calm';
  if (sneeze) {{
    heroRot = sneeze.pose === 'sneeze_wind' ? 8 : -6;
    heroScaleY = sneeze.pose === 'sneeze_wind' ? 0.92 : 1.05;
    expr = sneeze.pose === 'sneeze_wind' ? 'windup' : 'surprise';
  }}
  const bump = actions.find(a => a.pose === 'bump');
  if (bump) {{ buddyX = 10; heroRot = -4; expr = 'curious'; }}
  const react = actions.find(a => a.kind === 'react');
  if (react) {{ buddyX = 16; expr = 'surprise'; }}
  const lock = beat && (beat.actions||[]).find(a => a.pose === 'lock');
  if (lock && local >= lock.at) {{ propRot = -8; heroY = -6; expr = 'proud'; }}
  document.getElementById('exprTag').textContent = 'expr ' + expr;
  const mouth = mouthAt(frame);
  document.getElementById('mouthTag').textContent = 'mouth ' + mouth;
  const mouthEl = document.getElementById('mouth');
  mouthEl.style.height = (mouth === 'wide' ? '8px' : mouth === 'round' ? '6px' : '3px');
  mouthEl.style.borderRadius = (mouth === 'smile' || mouth === 'closed') ? '2px' : '6px';
  mouthEl.style.top = (mouth === 'wide' ? '16px' : '18px');
  const pstate = propStateFromActions(actions, local, beat);
  document.getElementById('propTag').textContent = 'prop ' + pstate;
  const tint = {{ idle:'#f0c27a', armed:'#e8a87c', airborne:'#f5d08a', impact:'#fff0c8', settled:'#c9843e', locked:'#8f5a2a' }};
  prop.querySelector('.shape').style.background = 'linear-gradient(180deg,' + (tint[pstate]||'#f0c27a') + ',#c9843e)';

  const breath = 1 + Math.sin(twosFrame / 12) * 0.015;
  const blinkCycle = (twosFrame + (beat ? beat.from : 0)) % 90;
  let lidScale = 1;
  if (blinkCycle < 3) lidScale = 0.08 + (1-blinkCycle/3)*0.92;
  else if (blinkCycle < 4) lidScale = 0.08;
  else if (blinkCycle < 9) lidScale = 0.08 + (blinkCycle-4)/5*0.92;
  lid.style.transform = 'scaleY(' + lidScale + ')';

  hero.style.transform = 'translateY(' + heroY + 'px) rotate(' + heroRot + 'deg) scale(' + (flip * scale) + ',' + (heroScaleY * breath * scale) + ')';
  buddy.style.transform = 'translateX(' + buddyX + 'px) scale(1,' + breath + ')';
  prop.style.transform = 'translateY(' + propY + 'px) rotate(' + propRot + 'deg)';
  prop.querySelector('.shadow').style.opacity = String(0.45 - propLift * 0.25);
  prop.querySelector('.shadow').style.transform = 'scaleX(' + (1 + propLift) + ')';

  const impact = actions.find(a => a.kind === 'impact');
  document.getElementById('flash').style.opacity = impact ? '1' : '0';
  if (impact) {{
    const stage = document.getElementById('stage');
    const shake = Math.sin((local - impact.at) * 1.8) * Math.max(0, 6 - (local - impact.at));
    stage.style.transform = 'translateX(' + shake + 'px)';
  }} else {{
    document.getElementById('stage').style.transform = '';
  }}

  const wipeEl = document.getElementById('wipe');
  if (beat && beat.cam === 'wipe' && local < 10) {{
    wipeEl.style.transform = 'scaleX(' + (1 - local/10) + ')';
  }} else {{
    wipeEl.style.transform = 'scaleX(0)';
  }}

  const cap = document.getElementById('caption');
  const cue = actions.find(a => a.kind === 'caption_cue');
  if (cue && beat && beat.caption) {{
    cap.textContent = beat.caption;
    cap.style.opacity = '1';
  }} else {{
    cap.style.opacity = '0';
  }}

  document.getElementById('actions').innerHTML = actions.map(a =>
    '<li>'+a.kind+(a.target?(' · '+a.target):'')+(a.pose?(' · '+a.pose):'')+(a.fx?(' · ['+a.fx.join(',')+']'):'')+' @'+a.at+'</li>'
  ).join('') || '<li>(living / none)</li>';
}}

frameEl.oninput = render;
document.getElementById('prev').onclick = () => {{ frameEl.value = Math.max(0, Number(frameEl.value)-12); render(); }};
document.getElementById('next').onclick = () => {{ frameEl.value = Math.min(duration-1, Number(frameEl.value)+12); render(); }};
let playing = false, timer = null;
document.getElementById('play').onclick = () => {{
  playing = !playing;
  document.getElementById('play').textContent = playing ? 'Pause' : 'Play';
  if (playing) {{
    timer = setInterval(() => {{
      let v = Number(frameEl.value) + 1;
      if (v >= duration) v = 0;
      frameEl.value = v; render();
    }}, 1000/fps);
  }} else if (timer) {{ clearInterval(timer); timer = null; }}
}};
if (look) frameEl.value = look;
render();
</script>
</body>
</html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
