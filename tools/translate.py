#!/usr/bin/env python3
"""
ÁUREA Centro Histórico: genera la versión en inglés (EN-US) del sitio con DeepL.

  DEEPL_API_KEY=... python3 tools/translate.py          # traduce y escribe en/
  python3 tools/translate.py --dry-run                   # sin DeepL: copia el texto (para probar)

Qué hace:
  - Traduce cada página en español (PAGES) a en/<página> con DeepL (tag_handling=html),
    más los atributos visibles (alt, aria-label, title, placeholder…), el <title>,
    las meta descripciones y el mensaje prellenado de WhatsApp.
  - Ajusta las rutas para que en/ use los mismos assets, pone lang="en", canonical,
    hreflang y el botón de idioma apuntando a la versión en español.
  - Traduce i18n/strings.json a js/i18n-en.js (textos del JavaScript) y
    api/i18n-en.json (correo del dossier).
  - Usa el glosario i18n/glossary.tsv (nombres propios y términos fijos).
  - Guarda cada traducción en i18n/cache.json: solo se paga en DeepL lo que cambió.
  - i18n/fixes.json: correcciones manuales [["texto en inglés", "texto corregido"], …]
    que se aplican al final; sirven para ajustar una traducción sin tocar el código.

Solo usa la biblioteca estándar de Python 3.
"""
import hashlib, html, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ['index.html', 'nosotros.html', 'contacto.html', 'terminos.html', 'aviso-de-privacidad.html']
SITE = 'https://aureacentrohistorico.mx/'
DRY = '--dry-run' in sys.argv
KEY = os.environ.get('DEEPL_API_KEY', '').strip()
API = 'https://api-free.deepl.com/v2' if KEY.endswith(':fx') else 'https://api.deepl.com/v2'
CACHE_FILE = ROOT / 'i18n' / 'cache.json'
cache = json.loads(CACHE_FILE.read_text('utf-8')) if CACHE_FILE.exists() else {}
fixes = json.loads((ROOT / 'i18n' / 'fixes.json').read_text('utf-8')) if (ROOT / 'i18n' / 'fixes.json').exists() else []
# i18n/overrides.json: {"texto en español": "traducción revisada"} para textos cortos (JS, correo, alt…)
OVERRIDES = json.loads((ROOT / 'i18n' / 'overrides.json').read_text('utf-8')) if (ROOT / 'i18n' / 'overrides.json').exists() else {}
stats = {'chars': 0, 'cached': 0}
used = set()

ATTRS = ['alt', 'aria-label', 'title', 'placeholder', 'tooldescription', 'toolparamdescription', 'data-cap']
URL_ATTRS = ['src', 'href', 'data-src', 'data-roof', 'data-lb', 'poster']
EN_LINK_RELS = ('canonical', 'about', 'terms-of-service', 'privacy-policy')


# ---------------------------------------------------------------- DeepL
def deepl(path, data=None, method='POST', form=True, raw=False):
    body = None
    headers = {'Authorization': 'DeepL-Auth-Key ' + KEY}
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data, doseq=True).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        else:
            body = json.dumps(data).encode()
            headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(API + path, data=body, headers=headers, method=method)
    if raw:
        req.add_header('Accept', 'text/tab-separated-values')
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
    except urllib.error.HTTPError as e:
        why = {403: 'clave de DeepL inválida', 456: 'límite de DeepL alcanzado (caracteres o glosarios)'}.get(e.code, '')
        raise SystemExit(f'DeepL respondió {e.code} en {method} {path}: {why} {e.read()[:300]!r}')
    if raw:
        return body.decode('utf-8')
    return json.loads(body) if body else {}


def glossary_id():
    """Reutiliza el glosario ES→EN "aurea-es-en" de DeepL; lo reemplaza solo si cambió
    i18n/glossary.tsv. El plan gratis de DeepL no permite acumular glosarios, así que
    nunca se crea uno nuevo sin borrar antes el anterior."""
    tsv = (ROOT / 'i18n' / 'glossary.tsv').read_text('utf-8').strip()
    h = 'glossary:' + hashlib.sha1(tsv.encode()).hexdigest()
    used.add(h)
    gid = cache.get(h)
    mine = [g for g in deepl('/glossaries', method='GET').get('glossaries', []) if g.get('name') == 'aurea-es-en']
    if gid and any(g['glossary_id'] == gid for g in mine):
        return gid
    want = len([l for l in tsv.splitlines() if l.strip()])
    for g in mine:
        if not gid and g.get('entry_count') == want:
            entries = deepl(f"/glossaries/{g['glossary_id']}/entries", method='GET', raw=True).strip()
            if sorted(entries.splitlines()) == sorted(tsv.splitlines()):
                cache[h] = g['glossary_id']; return g['glossary_id']
    for g in mine:  # el glosario cambió: se borra el anterior antes de crear el nuevo
        deepl('/glossaries/' + g['glossary_id'], method='DELETE')
    g = deepl('/glossaries', {'name': 'aurea-es-en', 'source_lang': 'es', 'target_lang': 'en',
                              'entries': tsv, 'entries_format': 'tsv'})
    cache[h] = g['glossary_id']
    return g['glossary_id']


GLOSSARY = None


def translate(texts, html_mode=False):
    """Traduce una lista de textos ES→EN-US con caché. Devuelve la lista traducida."""
    global GLOSSARY
    out, todo = [None] * len(texts), []
    for i, t in enumerate(texts):
        k = ('h:' if html_mode else 't:') + hashlib.sha1(t.encode()).hexdigest()
        used.add(k)
        if not t.strip():
            out[i] = t
        elif t in OVERRIDES:
            out[i] = OVERRIDES[t]
        elif k in cache:
            out[i] = cache[k]; stats['cached'] += 1
        else:
            todo.append((i, k, t))
    if todo and DRY:
        for i, k, t in todo:
            out[i] = t
        return out
    if todo and not KEY:
        sys.exit('Falta DEEPL_API_KEY (o usa --dry-run para probar sin DeepL).')
    if todo and GLOSSARY is None:
        GLOSSARY = glossary_id()
    for n in range(0, len(todo), 40):
        part = todo[n:n + 40]
        data = {'text': [t for _, _, t in part], 'source_lang': 'ES', 'target_lang': 'EN-US',
                'glossary_id': GLOSSARY, 'preserve_formatting': '1'}
        if html_mode:
            data.update({'tag_handling': 'html', 'ignore_tags': 'x-keep', 'outline_detection': '0'})
        res = deepl('/translate', data)
        for (i, k, t), tr in zip(part, res['translations']):
            out[i] = cache[k] = tr['text']; stats['chars'] += len(t)
    return out


TAG = re.compile(r'<[^>]+>')


def same_tags(a, b):
    return sorted(TAG.findall(a)) == sorted(TAG.findall(b))


def by_fragments(src):
    """Traduce solo los textos entre etiquetas: la estructura queda idéntica."""
    pieces = TAG.split(src); tags = TAG.findall(src)
    idx = [i for i, x in enumerate(pieces) if re.search(r'[A-Za-zÁÉÍÓÚáéíóúñÑ]{2}', x)]
    trs = translate([pieces[i].strip() for i in idx])
    for i, t in zip(idx, trs):
        p = pieces[i]
        pieces[i] = p[:len(p) - len(p.lstrip())] + t + p[len(p.rstrip()):]
    stats['structure'] = stats.get('structure', 0) + 1
    return ''.join(p + (tags[k] if k < len(tags) else '') for k, p in enumerate(pieces))


def safe_html(parts, depth=0):
    """Traduce bloques HTML con contexto. Si DeepL pierde o inventa etiquetas en un bloque,
    se traduce ese bloque línea por línea, y si una línea sigue mal, por fragmentos de texto."""
    out = []
    for src, tr in zip(parts, translate(parts, html_mode=True)):
        if same_tags(src, tr):
            out.append(tr)
        elif depth == 0 and src.count('\n') > 1:
            lines = src.split('\n')
            out.append('\n'.join(safe_html(lines, 1)))
        else:
            out.append(by_fragments(src))
    return out


def fix(s):
    for a, b in fixes:
        s = s.replace(a, b)
    return s


# ---------------------------------------------------------------- páginas
def keep(s, store):
    """Aparta lo que DeepL no debe tocar (scripts, svg, botón de idioma) en marcadores <x-keep>."""
    def sub(m):
        store.append(m.group(0)); return f'<x-keep data-k="{len(store) - 1}"></x-keep>'
    s = re.sub(r'<script\b.*?</script>', sub, s, flags=re.S)
    s = re.sub(r'<svg\b.*?</svg>', sub, s, flags=re.S)
    s = re.sub(r'<!-- lang -->.*?<!-- /lang -->', sub, s, flags=re.S)
    # párrafos que ya están en inglés a propósito (lang="en"): se dejan tal cual
    s = re.sub(r'<(p|h1|h2|h3|span)\b[^>]*\blang="en"[^>]*>.*?</\1>', sub, s, flags=re.S)
    return s


def unkeep(s, store):
    for i, v in enumerate(store):
        tag = f'<x-keep data-k="{i}"></x-keep>'
        if tag not in s:
            raise SystemExit(f'DeepL perdió un marcador ({tag}); revisa la página.')
        s = s.replace(tag, v)
    return s


VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
TRANSPARENT = {'main', 'body', 'html'}


def chunks(body):
    """Parte el <body> en elementos completos de primer nivel (cada uno con sus etiquetas
    de apertura y cierre), para que DeepL nunca reciba HTML desbalanceado. <main>, </body>
    y </html> quedan como bloques propios que no se traducen."""
    out, start, depth = [], 0, 0
    for m in re.finditer(r'<(/?)([a-zA-Z][\w-]*)[^>]*?(/?)>|<!--.*?-->', body, re.S):
        if m.group(0).startswith('<!--'):
            continue
        closing, name, selfclose = m.group(1) == '/', m.group(2).lower(), m.group(3) == '/'
        if name in TRANSPARENT:
            if depth == 0:
                if start < m.start(): out.append(body[start:m.start()])
                out.append(m.group(0)); start = m.end()
            continue
        if closing:
            depth -= 1
        elif name not in VOID and not selfclose:
            depth += 1
        if depth == 0:
            out.append(body[start:m.end()]); start = m.end()
    if start < len(body):
        out.append(body[start:])
    return out


def en_url(v, page_map):
    if v.startswith(SITE):
        path = v[len(SITE):].split('#')[0]
        if path in ('', 'index.html') or path in page_map:
            return SITE + 'en/' + ('' if path in ('', 'index.html') else path)
        return v
    if not v or re.match(r'^(https?:|//|#|mailto:|tel:|data:|javascript:|/)', v):
        return v
    path = v.split('#')[0].split('?')[0]
    if path in ('./', '.', '') or path in page_map:
        return v  # las páginas existen también dentro de en/
    return '../' + v


def translate_attrs(s):
    rx = re.compile(r'(\s(' + '|'.join(re.escape(a) for a in ATTRS) + r')=")([^"]*)(")')
    vals = sorted({html.unescape(m.group(3)) for m in rx.finditer(s) if re.search(r'[A-Za-zÁÉÍÓÚáéíóúñÑ]{2}', m.group(3))})
    tr = dict(zip(vals, translate(vals)))
    return rx.sub(lambda m: m.group(1) + html.escape(fix(tr.get(html.unescape(m.group(3)), html.unescape(m.group(3)))), quote=True) + m.group(4), s)


def translate_meta(s):
    rx = re.compile(r'(<meta\s+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"\s+content=")([^"]*)(")')
    vals = [html.unescape(m.group(2)) for m in rx.finditer(s)]
    tr = dict(zip(vals, translate(vals)))
    s = rx.sub(lambda m: m.group(1) + html.escape(fix(tr[html.unescape(m.group(2))]), quote=True) + m.group(3), s)
    t = re.search(r'<title>(.*?)</title>', s, re.S)
    if t:
        s = s.replace(t.group(0), '<title>' + html.escape(fix(translate([html.unescape(t.group(1))])[0]), quote=False) + '</title>', 1)
    return s


def translate_whatsapp(s):
    rx = re.compile(r'(https://wa\.me/\d+\?text=)([^"&\s]+)')
    vals = sorted({urllib.parse.unquote(m.group(2)) for m in rx.finditer(s)})
    tr = dict(zip(vals, translate(vals)))
    return rx.sub(lambda m: m.group(1) + urllib.parse.quote(fix(tr[urllib.parse.unquote(m.group(2))])), s)


def lang_block(page, to_en):
    """Botón de idioma: en la versión inglesa apunta a la española y marca EN como activo."""
    es_href = '../' + ('' if page == 'index.html' else page)
    return ('<!-- lang --><div class="lang" translate="no" aria-label="Language / Idioma">'
            f'<a class="lang__opt" href="{es_href}" hreflang="es" lang="es">ES</a>'
            '<span class="lang__opt is-on" aria-current="true">EN</span></div><!-- /lang -->')


def build_page(page):
    src = (ROOT / page).read_text('utf-8')
    head, body = re.match(r'(.*?<body[^>]*>)(.*)', src, re.S).groups()
    store = []
    body = keep(body, store)
    parts = chunks(body)
    body = ''.join(safe_html(parts))
    body = fix(unkeep(body, store))
    s = head + body
    s = translate_meta(s)
    s = translate_attrs(s)
    s = translate_whatsapp(s)
    # idioma, locale y botón
    s = s.replace('<html lang="es">', '<html lang="en">', 1).replace('content="es_MX"', 'content="en_US"')
    # rutas: assets compartidos y enlaces a la versión inglesa
    page_map = set(PAGES)
    # <link rel="canonical|about|…" href="https://aureacentrohistorico.mx/…"> → su versión en /en/
    s = re.sub(r'(<link rel="(?:' + '|'.join(EN_LINK_RELS) + r')"[^>]*?href=")([^"]+)(")',
               lambda m: m.group(1) + en_url(m.group(2), page_map) + m.group(3), s)
    # rutas relativas (assets, css, js, api) → ../ ; las absolutas no cambian
    def fix_url(m):
        attr, v = m.group(1), m.group(2)
        if re.match(r'^(https?:|//|#|mailto:|tel:|data:|javascript:|/)', v):
            return m.group(0)
        return f' {attr}="{en_url(v, page_map)}"'
    s = re.sub(r' (' + '|'.join(URL_ATTRS) + r')="([^"]*)"', fix_url, s)
    s = re.sub(r'(srcset=")([^"]+)(")', lambda m: m.group(1) + ', '.join(('../' + x.strip()) if not re.match(r'^(https?:|/)', x.strip()) else x.strip() for x in m.group(2).split(',')) + m.group(3), s)
    # botón de idioma (después de ajustar rutas: su enlace ya apunta a la versión española)
    s = re.sub(r'<!-- lang -->.*?<!-- /lang -->', lambda m: lang_block(page, True), s, flags=re.S)
    # hreflang: alternativas en español e inglés
    es_url = SITE + ('' if page == 'index.html' else page)
    en_full = SITE + 'en/' + ('' if page == 'index.html' else page)
    s = re.sub(r'<link rel="alternate" hreflang="[^"]+" href="[^"]*">\n?', '', s)
    alt = (f'<link rel="alternate" hreflang="es" href="{es_url}">\n'
           f'<link rel="alternate" hreflang="en" href="{en_full}">\n'
           f'<link rel="alternate" hreflang="x-default" href="{es_url}">\n')
    s = s.replace('</head>', alt + '</head>', 1)
    # textos del JavaScript en inglés, antes de main.js
    if 'js/main.js' in s:
        s = re.sub(r'(<script defer src="\.\./js/main\.js[^"]*"></script>)', r'<script defer src="../js/i18n-en.js?v=' + strings_version() + r'"></script>\n\1', s, count=1)
    s = '<!-- Generado por tools/translate.py con DeepL (EN-US). No editar a mano: edita la página en español. -->\n' + s
    check_structure(src, s, page)
    out = ROOT / 'en' / page
    out.parent.mkdir(exist_ok=True)
    out.write_text(s, 'utf-8')
    print('ok', 'en/' + page)


def tag_names(doc):
    from collections import Counter
    return Counter(m.group(1) + m.group(2).lower() for m in re.finditer(r'<(/?)([a-zA-Z][\w-]*)', doc))


def check_structure(es, en, page):
    """La página en inglés debe tener exactamente las mismas etiquetas que la española
    (sin contar las que el script añade: hreflang y el script de textos en inglés)."""
    a, b = tag_names(es), tag_names(en)
    b['link'] -= 0; b['script'] -= 1 if 'i18n-en.js' in en else 0; b['/script'] -= 1 if 'i18n-en.js' in en else 0
    diff = {k: b[k] - a[k] for k in set(a) | set(b) if b[k] != a[k]}
    if diff:
        raise SystemExit(f'en/{page}: la estructura HTML no coincide con la versión en español: {diff}')


_sv = None
def strings_version():
    global _sv
    if _sv is None:
        _sv = hashlib.sha1((ROOT / 'i18n' / 'strings.json').read_bytes() + json.dumps(fixes).encode()).hexdigest()[:8]
    return _sv


def build_strings():
    data = json.loads((ROOT / 'i18n' / 'strings.json').read_text('utf-8'))
    def tr_list(lst, html_mode):
        # Las llaves {x} se protegen como etiquetas para que DeepL no las traduzca.
        prot = [re.sub(r'\{(\w+)\}', r'<x-keep data-v="\1"></x-keep>', x) for x in lst]
        res = translate(prot, html_mode=True)
        return {x: OVERRIDES.get(x) or fix(re.sub(r'<x-keep data-v="(\w+)"></x-keep>', r'{\1}', r)) for x, r in zip(lst, res)}
    js = tr_list(data['js'], False)
    (ROOT / 'js' / 'i18n-en.js').write_text(
        '/* Generado por tools/translate.py con DeepL (EN-US). No editar a mano: edita i18n/strings.json. */\n'
        'window.I18N = ' + json.dumps(js, ensure_ascii=False, indent=1) + ';\n', 'utf-8')
    em = tr_list(data['email'], True)
    (ROOT / 'api' / 'i18n-en.json').write_text(json.dumps(em, ensure_ascii=False, indent=1) + '\n', 'utf-8')
    print('ok js/i18n-en.js, api/i18n-en.json')


if __name__ == '__main__':
    try:
        build_strings()
        for p in PAGES:
            build_page(p)
    finally:
        if not DRY:
            cache = {k: v for k, v in cache.items() if k in used or k.startswith('glossary:')}
            CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True) + '\n', 'utf-8')
    print(f"DeepL: {stats['chars']} caracteres nuevos, {stats['cached']} desde caché, "
          f"{stats.get('structure', 0)} bloques re-traducidos por fragmentos" + (' (dry-run)' if DRY else ''))
