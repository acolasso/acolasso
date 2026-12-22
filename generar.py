"""Dibuja la escena del perfil con datos reales de GitHub y Open-Meteo.

Uso: GITHUB_TOKEN=... python3 generar.py salida.svg
Solo usa la biblioteca estándar. También actualiza la lista de PRs del README.
"""
import json, os, random, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

USUARIO = "acolasso"
CIUDAD, LAT, LON, ZONA = "Montevideo", -34.9, -56.16, "America/Montevideo"
W, H, SILL = 1000, 600, 470
INK = "#20263a"


def pedir(url, cuerpo=None, token=None):
    cab = {"User-Agent": "perfil-readme"}
    if token:
        cab["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, json.dumps(cuerpo).encode() if cuerpo else None, cab)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def datos_github(token):
    q = """query($u:String!,$s:String!){
      user(login:$u){createdAt contributionsCollection{contributionCalendar{totalContributions}}}
      search(query:$s,type:ISSUE,first:100){issueCount nodes{... on PullRequest{
        title url mergedAt repository{nameWithOwner isPrivate stargazerCount}}}}}"""
    # is:public: nunca se publica nada de repos privados.
    s = f"author:{USUARIO} is:pr is:merged is:public -user:{USUARIO} sort:created-desc"
    r = pedir("https://api.github.com/graphql", {"query": q, "variables": {"u": USUARIO, "s": s}}, token)
    if r.get("errors"):
        raise SystemExit(f"GitHub respondió con error: {r['errors']}")
    u, b = r["data"]["user"], r["data"]["search"]
    prs = [p for p in b["nodes"] if p and not p["repository"]["isPrivate"]]
    repos = {p["repository"]["nameWithOwner"]: p["repository"]["stargazerCount"] for p in prs}
    return {
        "contribuciones": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "prs": b["issueCount"], "estrellas": sum(repos.values()),
        "desde": int(u["createdAt"][:4]), "lista": prs,
    }


def datos_clima():
    r = pedir("https://api.open-meteo.com/v1/forecast?"
              f"latitude={LAT}&longitude={LON}&timezone={ZONA}&forecast_days=1"
              "&current=temperature_2m,apparent_temperature,wind_speed_10m,weather_code"
              "&daily=sunrise,sunset")
    c, d = r["current"], r["daily"]
    ahora = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=r["utc_offset_seconds"])
    return {"temp": round(c["temperature_2m"]), "sens": round(c["apparent_temperature"]),
            "viento": round(c["wind_speed_10m"]), "codigo": c["weather_code"], "ahora": ahora,
            "sale": datetime.fromisoformat(d["sunrise"][0]), "pone": datetime.fromisoformat(d["sunset"][0])}


def tipo_clima(c):
    if c == 0: return "despejado", "Despejado"
    if c in (1, 2): return "nubes", "Algo nublado"
    if c == 3: return "cubierto", "Nublado"
    if c in (45, 48): return "niebla", "Niebla"
    if c in (71, 73, 75, 77, 85, 86): return "nieve", "Nieve"
    if c >= 95: return "tormenta", "Tormenta"
    return "lluvia", "Llovizna" if c < 60 else "Lluvia"


def fase(k):
    m = timedelta(minutes=45)
    if abs(k["ahora"] - k["sale"]) < m: return "amanecer"
    if abs(k["ahora"] - k["pone"]) < m: return "atardecer"
    return "dia" if k["sale"] < k["ahora"] < k["pone"] else "noche"


# cielo arriba, cielo abajo, edificios lejanos, edificios, río, texto, ventana apagada
PALETA = {
    "noche": ("#141b45", "#4d4a8c", "#38397a", "#1d2150", "#2a3170", "#fff6e0", "#2b3069"),
    "amanecer": ("#5a6fb0", "#ffc2a1", "#a884a8", "#5b4a7c", "#c793a5", "#ffffff", "#6d5b8d"),
    "dia": ("#3f9fd0", "#c3e8ee", "#8fc3d4", "#4d86a3", "#5fa9bd", INK, "#6299b3"),
    "atardecer": ("#3c3478", "#ff9966", "#a55b80", "#4b2c62", "#b9607a", "#fff6e0", "#5e3b74"),
}
GRIS = {"dia": ("#5c7f95", "#b9cdd3"), "amanecer": ("#5f6b8f", "#d3b9b8")}


def nube(x, y, e, color, op, dur):
    return (f'<g transform="translate({x} {y}) scale({e})" opacity="{op}"><path class="nube" style="animation-duration:{dur}s" fill="{color}" '
            'd="M-90 22C-122 22-122-16-88-16C-84-50-34-58-20-32C2-62 60-48 58-14C98-20 104 22 72 22Z"/></g>')


def cielo(f, t):
    r, o = random.Random(7), []
    if t in ("despejado", "nubes"):
        if f == "noche":
            for _ in range(46):
                o.append(f'<circle cx="{r.randint(0, W)}" cy="{r.randint(8, 270)}" r="{r.choice([1, 1.4, 2])}" fill="#fff6e0" opacity="{r.uniform(.35, .95):.2f}"/>')
            o.append('<path d="M925 52A44 44 0 1 0 957 116A36 36 0 1 1 925 52Z" fill="#ffeeb8"/>')
        else:
            y = 90 if f == "dia" else 250
            o.append(f'<circle cx="905" cy="{y}" r="66" fill="#ffe08a" opacity=".3"/><circle cx="905" cy="{y}" r="46" fill="#ffd45e"/>')
    if t != "despejado":
        color = {"noche": "#7d7fb8", "atardecer": "#e8a08f"}.get(f, "#ffffff")
        if t in ("lluvia", "tormenta"): color = "#6d7396" if f == "noche" else "#8698a8"
        pos = [(880, 120, .9, 60), (470, 70, .7, 80)]
        if t != "nubes": pos += [(690, 66, 1.25, 70), (745, 175, .7, 90), (985, 60, 1.2, 75), (560, 150, .6, 85)]
        o += [nube(x, y, e, color, .62, d) for x, y, e, d in pos]
    return "".join(o)


def precipitacion(t):
    r, o = random.Random(3), []
    if t in ("lluvia", "tormenta"):
        for _ in range(70):
            x, y = r.randint(0, W + 80), r.randint(-460, 0)
            o.append(f'<path d="M{x} {y}l-7 24M{x} {y + 460}l-7 24"/>')
        g = f'<g class="lluvia" stroke="#d9ecff" stroke-width="2.4" stroke-linecap="round" opacity=".6">{"".join(o)}</g>'
        if t == "tormenta":
            g += '<path class="rayo" d="M470 90L432 178H462L440 262L512 152H478L500 90Z" fill="#ffe98a"/>'
        return g
    if t == "nieve":
        for _ in range(60):
            x, y = r.randint(0, W), r.randint(-460, 0)
            o.append(f'<circle cx="{x}" cy="{y}" r="4"/><circle cx="{x}" cy="{y + 460}" r="4"/>')
        return f'<g class="nieve" fill="#fff" opacity=".9">{"".join(o)}</g>'
    if t == "niebla":
        return '<rect y="230" width="1000" height="240" fill="#e8edf0" opacity=".45"/><rect y="320" width="1000" height="150" fill="#e8edf0" opacity=".35"/>'
    return ""


def ciudad(p, total):
    """Cada ventana encendida es una contribución (o `unidad`, si no entran)."""
    _, _, lejos, cerca, rio, _, apagada = p
    r, o, vent, y0 = random.Random(21), [], [], 418
    x = -10
    while x < W:
        w, h = r.randint(34, 74), r.randint(70, 128)
        o.append(f'<rect x="{x}" y="{y0 - h}" width="{w + 1}" height="{h}" fill="{lejos}"/>')
        x += w
    # Palacio Salvo
    o.append(f'<g fill="{cerca}"><path d="M296 418V292H308V276Q318 258 328 276V286H336V214H344V196H350V180Q366 146 382 180V196H388V214H396V286H404V276Q414 258 424 276V292H436V418Z"/>'
             '<rect x="364.500" y="134" width="3" height="34"/><circle cx="340" cy="210" r="6"/><circle cx="392" cy="210" r="6"/></g>')
    vent += [(306 + 15 * i, 304 + 19 * j) for i in range(9) for j in range(6)]
    vent += [(346 + 15 * i, 222 + 19 * j) for i in range(3) for j in range(4)]
    for x, w, h in [(-6, 62, 92), (56, 48, 134), (104, 72, 74), (176, 54, 118), (230, 66, 88), (436, 58, 104), (494, 52, 76),
                    (546, 70, 120), (616, 60, 90), (676, 66, 112), (742, 60, 80), (802, 70, 124), (872, 56, 92), (928, 80, 130)]:
        o.append(f'<rect x="{x}" y="{y0 - h}" width="{w + 1}" height="{h}" fill="{cerca}"/>')
        if x < 500:  # las que tapan los gatos no cuentan
            for i in range((w - 12) // 15):
                for j in range((h - 14) // 19):
                    vent.append((x + 10 + 15 * i, y0 - h + 12 + 19 * j))
    vent = [v for v in vent if 4 < v[0] < 985]
    unidad = next(u for u in (1, 2, 5, 10, 20, 50, 100, 200, 500) if total <= u * len(vent) or u == 500)
    n = min(len(vent), round(total / unidad))
    r.shuffle(vent)
    for i, (a, b) in enumerate(vent):
        c = "#ffd86b" if i < n else apagada
        o.append(f'<rect x="{a}" y="{b}" width="7" height="10" fill="{c}"/>')
    o.append(f'<rect y="418" width="1000" height="60" fill="{rio}"/><g stroke="#fff" stroke-width="2.500" stroke-linecap="round" opacity=".28">'
             '<path d="M60 436h70M210 450h46M330 434h84M470 452h52M930 438h50"/></g>')
    return "".join(o), unidad


def ojos(cx, cy, d, color, cerrados, rx=14):
    if cerrados:
        return "".join(f'<path d="M{cx + s * d - 13} {cy}q13 11 26 0" fill="none" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>' for s in (-1, 1))
    o = "".join(f'<ellipse cx="{cx + s * d}" cy="{cy}" rx="{rx}" ry="15" fill="{color}" stroke="{INK}" stroke-width="3"/>'
                f'<ellipse cx="{cx + s * d}" cy="{cy}" rx="6.500" ry="11.500" fill="{INK}"/><circle cx="{cx + s * d + 4}" cy="{cy - 6}" r="3.600" fill="#fff"/>' for s in (-1, 1))
    return f'<g class="ojos" style="transform-origin:{cx}px {cy}px">{o}</g>'


def cara(cx, cy, nariz, bigotes):
    return (f'<path d="M{cx - 7} {cy}h14q1 3-7 9q-8-6-7-9Z" fill="{nariz}" stroke="{INK}" stroke-width="2.500" stroke-linejoin="round"/>'
            f'<path d="M{cx} {cy + 9}v5m-13 0q6 9 13 0q7 9 13 0" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M{cx - 34} {cy + 4}l-44-7M{cx - 34} {cy + 12}l-42 6M{cx + 34} {cy + 4}l44-7M{cx + 34} {cy + 12}l42 6" stroke="{bigotes}" stroke-width="2.200" stroke-linecap="round"/>')


def gorro(x, y, e, giro):
    """Gorro navideño; (x, y) es el centro del borde blanco."""
    return f'''<g transform="translate({x} {y}) rotate({giro}) scale({e})" stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round">
<path d="M-36 -4C-32 -44 -8 -70 20 -66C44 -62 56 -44 58 -26C46 -36 36 -38 28 -34C34 -24 36 -14 36 -4Z" fill="#d8343f"/><path d="M28 -34C22 -42 14 -46 6 -46" fill="none"/>
<circle cx="58" cy="-20" r="11" fill="#fffaf1"/><rect x="-43" y="-12" width="86" height="20" rx="10" fill="#fffaf1"/></g>'''


def javi(x, y, dormido, navidad):
    t = f'stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"'
    cola = "M44 -16C96 -8 116 -40 98 -76C90 -94 98 -108 110 -110"
    return f'''<g transform="translate({x} {y})">
<g class="cola" style="transform-origin:46px -14px"><path d="{cola}" fill="none" stroke="{INK}" stroke-width="32" stroke-linecap="round"/><path d="{cola}" fill="none" stroke="#97a3b3" stroke-width="24" stroke-linecap="round"/></g>
<path d="M-64 0C-92 -44 -66 -126 -42 -156H42C66 -126 92 -44 64 0Z" fill="url(#plata)" {t}/>
<path d="M-26 -134Q0 -112 26 -134Q24 -84 0 -68Q-24 -84 -26 -134Z" fill="#b4bfcc"/>
<path d="M-50 -4C-60 -30 -48 -56 -36 -62M50 -4C60 -30 48 -56 36 -62" fill="none" {t}/>
<path d="M-33 -4V-62M33 -4V-62M0 -10V-54" fill="none" {t}/>
<path d="M-40 0q-2-20 20-20t20 20ZM0 0q-2-20 20-20t20 20Z" fill="#b4bfcc" {t}/>
<g class="cabeza-javi" style="transform-origin:0px -150px">
<path d="M-60 -196L-58 -262Q-56 -268 -50 -264L-8 -234ZM60 -196L58 -262Q56 -268 50 -264L8 -234Z" fill="#8f9bac" {t}/>
<path d="M-49 -214L-48 -246L-26 -230ZM49 -214L48 -246L26 -230Z" fill="#dba6ac"/>
<path d="M0 -240C44 -240 72 -214 72 -182C72 -148 40 -132 0 -132S-72 -148 -72 -182C-72 -214 -44 -240 0 -240Z" fill="url(#plataCara)" {t}/>
<ellipse cx="-13" cy="-155" rx="19" ry="14" fill="#c3ccd7"/><ellipse cx="13" cy="-155" rx="19" ry="14" fill="#c3ccd7"/>
{ojos(0, -188, 31, "#e9b63f", dormido)}{cara(0, -170, "#6d7486", "#f7f9fb")}{gorro(0, -236, 1, -6) if navidad else ""}</g></g>'''


def oli(x, y, navidad):
    t = f'stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"'
    cuerpo = "M-104 0C-124 -62 -72 -108 4 -106C84 -104 128 -62 116 0Z"
    cab = "M-46 -190C-6 -190 20 -166 20 -136C20 -104 -10 -90 -46 -90S-112 -104 -112 -136C-112 -166 -86 -190 -46 -190Z"
    cola = "M100 -20C148 -22 150 -72 128 -94C112 -112 122 -134 140 -132"
    return f'''<g transform="translate({x} {y})">
<g class="cola lenta" style="transform-origin:102px -18px"><path d="{cola}" fill="none" stroke="{INK}" stroke-width="30" stroke-linecap="round"/><path d="{cola}" fill="none" stroke="#e98a3a" stroke-width="22" stroke-linecap="round"/><path d="M128 -94C112 -112 122 -134 140 -132" fill="none" stroke="#343040" stroke-width="22" stroke-linecap="round"/></g>
<clipPath id="cu"><path d="{cuerpo}"/></clipPath><clipPath id="ca"><path d="{cab}"/></clipPath>
<path d="{cuerpo}" fill="#fffaf1"/><g clip-path="url(#cu)"><path d="M14 -120C6 -84 34 -62 62 -72C84 -80 96 -60 130 -66V-130Z" fill="#e98a3a"/><path d="M66 -74C52 -44 74 -22 100 -30L140 -20V-84C104 -88 84 -82 66 -74Z" fill="#343040"/><path d="M-6 0C-10 -30 28 -40 42 -18L46 6Z" fill="#e98a3a"/></g>
<path d="{cuerpo}" fill="none" {t}/><path d="M44 0C36 -34 62 -56 88 -46" fill="none" {t}/>
<path d="M-40 -6q0-18 20-18t20 24h-40Z" fill="#fffaf1" {t}/>
<path d="M-94 -14C-94 -30 -62 -30 -62 -14V24Q-62 38 -78 38T-94 24Z" fill="#fffaf1" {t}/><path d="M-83 36v-8M-73 36v-8" {t} style="stroke-width:3"/>
<g class="cabeza-oli" style="transform-origin:-46px -96px">
<path d="M-102 -150L-100 -210Q-98 -216 -92 -212L-54 -184Z" fill="#e98a3a" {t}/><path d="M10 -150L8 -210Q6 -216 0 -212L-38 -184Z" fill="#343040" {t}/>
<path d="M-92 -166L-91 -195L-71 -180ZM0 -166L-1 -195L-21 -180Z" fill="#f3b3b3"/>
<path d="{cab}" fill="#fffaf1"/><g clip-path="url(#ca)"><path d="M-120 -200H-54C-50 -170 -54 -150 -66 -128C-78 -112 -100 -118 -120 -122Z" fill="#e98a3a"/><path d="M-36 -200H30V-126C10 -112 -16 -116 -26 -134C-34 -150 -40 -176 -36 -200Z" fill="#343040"/><path d="M-8 -200L0 -176L12 -168L30 -200Z" fill="#e98a3a"/></g><path d="{cab}" fill="none" {t}/>
{ojos(-46, -142, 29, "#9ed27a", False)}{cara(-46, -125, "#ee8f97", "#fffaf1")}{gorro(-46, -187, .82, 5) if navidad else ""}</g></g>'''


def anteojos(x, y):
    return f'''<g transform="translate({x} {y})" stroke="{INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round">
<path d="M-54 -26L-34 -40M54 -26L34 -40" fill="none"/><path d="M-56 -28H-8L-12 -6Q-14 0 -20 0H-44Q-50 0 -52 -6Z" fill="#fff" fill-opacity=".4"/>
<path d="M8 -28H56L52 -6Q50 0 44 0H20Q14 0 12 -6Z" fill="{INK}"/><path d="M-8 -24Q0 -29 8 -24" fill="none"/><path d="M20 -20l10 0" stroke="#fff" stroke-width="3" opacity=".6"/></g>'''


def miles(n):
    return f"{n:,}".replace(",", ".")


def dibujar(g, k):
    t, texto = tipo_clima(k["codigo"])
    f = fase(k)
    p = list(PALETA[f])
    if t not in ("despejado", "nubes") and f in GRIS:
        p[0], p[1] = GRIS[f]
    edificios, unidad = ciudad(p, g["contribuciones"])
    dormido = k["ahora"].hour < 7
    navidad = k["ahora"].month == 12  # gorros solo en diciembre
    alto_javi, alto_oli = (156, 214) if navidad else (200, 252)
    hora = k["ahora"].strftime("%H:%M")
    ventanas = "una ventana encendida cada una" if unidad == 1 else f"una ventana encendida cada {unidad}"
    datos = [(40, miles(g["contribuciones"]), "contribuciones en 12 meses", ventanas),
             (340, miles(g["prs"]), "PRs mergeados", "en proyectos de otra gente"),
             (580, miles(g["estrellas"]), "estrellas", "suman esos proyectos"),
             (800, f'{k["ahora"].year - g["desde"]} años', "en GitHub", f'desde {g["desde"]}')]
    fila = ""
    for x, n, a, b in datos:
        fila += f'<text x="{x}" y="541" class="n">{n}</text><text x="{x}" y="564" class="a">{a}</text><text x="{x}" y="585" class="b">{b}</text>'
    alt = (f"Javi, gato gris plateado, y Oli, gata calicó, en una ventana de {CIUDAD}{", con gorros navideños" if navidad else ""}. {texto}, {k['temp']} °C a las {hora}. "
           f"{g['contribuciones']} contribuciones en 12 meses y {g['prs']} PRs mergeados en proyectos de otra gente.")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t"><title id="t">{escape(alt)}</title>
<defs><linearGradient id="cielo" x2="0" y2="1"><stop stop-color="{p[0]}"/><stop offset=".72" stop-color="{p[1]}"/></linearGradient>
<linearGradient id="plata" x2="1" y2="1"><stop stop-color="#c3ccd7"/><stop offset="1" stop-color="#8793a5"/></linearGradient>
<linearGradient id="plataCara" x2=".6" y2="1"><stop stop-color="#ccd4de"/><stop offset="1" stop-color="#97a3b3"/></linearGradient>
<clipPath id="m"><rect width="{W}" height="{H}" rx="18"/></clipPath><clipPath id="v"><rect width="{W}" height="{SILL}"/></clipPath></defs>
<style>
text{{font-family:ui-rounded,"SF Pro Rounded","Arial Rounded MT Bold",Nunito,"Trebuchet MS",sans-serif}}
.temp{{font-size:92px;font-weight:700;letter-spacing:-3px}}.c{{font-size:25px;font-weight:600}}.d{{font-size:20px}}
.n{{font-size:36px;font-weight:700;fill:#ffd86b}}.a{{font-size:19px;font-weight:600;fill:#fff8ea}}.b{{font-size:16px;fill:#c5dedb}}
.nombre{{font-size:22px;font-weight:700;text-anchor:middle}}
.cola{{animation:cola 3.4s ease-in-out infinite alternate}}.lenta{{animation-duration:2.1s}}
.ojos{{animation:ojos 5.5s infinite}}.cabeza-oli .ojos{{animation-delay:-2s}}
.cabeza-oli{{animation:mira 9s ease-in-out infinite}}.cabeza-javi{{animation:respira 4s ease-in-out infinite alternate}}
.nube{{animation:nube 60s ease-in-out infinite alternate}}.lluvia{{animation:cae .9s linear infinite}}.nieve{{animation:cae 9s linear infinite}}.rayo{{animation:rayo 6s infinite}}
@keyframes cola{{from{{transform:rotate(-5deg)}}to{{transform:rotate(9deg)}}}}
@keyframes ojos{{0%,94%,100%{{transform:scaleY(1)}}97%{{transform:scaleY(.08)}}}}
@keyframes mira{{0%,40%,100%{{transform:rotate(0)}}50%,85%{{transform:rotate(-8deg)}}}}
@keyframes respira{{to{{transform:translateY(2.5px)}}}}
@keyframes nube{{to{{transform:translateX(-60px)}}}}
@keyframes cae{{to{{transform:translateY(460px)}}}}
@keyframes rayo{{0%,90%,94%,100%{{opacity:0}}92%,96%{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<g clip-path="url(#m)"><g clip-path="url(#v)"><rect width="{W}" height="{SILL}" fill="url(#cielo)"/>{cielo(f, t)}{edificios}{precipitacion(t)}</g>
<g fill="{p[5]}"><text x="38" y="112" class="temp">{k["temp"]}°</text><text x="42" y="150" class="c">{texto}</text>
<text x="42" y="179" class="d">Sensación {k["sens"]}°, viento {k["viento"]} km/h</text><text x="42" y="206" class="d">{CIUDAD}, {hora}</text>
<text x="630" y="{alto_javi}" class="nombre">Javi</text><text x="794" y="{alto_oli}" class="nombre">Oli</text></g>
<rect y="{SILL - 12}" width="{W}" height="32" fill="#f1e7d3"/><rect y="{SILL + 20}" width="{W}" height="110" fill="#125a5e"/><rect y="{SILL + 20}" width="{W}" height="7" fill="#0b4246"/>
{anteojos(470, SILL)}{javi(630, SILL + 4, dormido, navidad)}{oli(840, SILL + 4, navidad)}
{fila}
</g></svg>'''


def actualizar_readme(prs):
    ruta = Path(__file__).with_name("README.md")
    limpio = lambda s: re.sub(r"([\\*_\[\]<>|@])", r"\\\1", s)
    lista = "\n".join(f"- [{p['repository']['nameWithOwner']}]({p['url']}): {limpio(p['title'])}" for p in prs[:6])
    viejo = ruta.read_text()
    nuevo = re.sub(r"(<!-- prs -->\n).*?(<!-- /prs -->)", lambda m: m[1] + lista + "\n" + m[2], viejo, flags=re.S)
    if nuevo != viejo:
        ruta.write_text(nuevo)


if __name__ == "__main__":
    g, k = datos_github(os.environ["GITHUB_TOKEN"]), datos_clima()
    salida = Path(sys.argv[1])
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(dibujar(g, k))
    actualizar_readme(g["lista"])
    print(f"{salida}: {g['contribuciones']} contribuciones, {g['prs']} PRs, {k['temp']}°, {fase(k)}")
