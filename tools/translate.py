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
import hashlib, html, json, os, re, sys, urllib.parse, urllib.request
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
stats = {'chars': 0, 'cached': 0}

ATTRS = ['alt', 'aria-label', 'title', 'placeholder', 'tooldescription', 'toolparamdescription', 'data-cap']
URL_ATTRS = ['src', 'href', 'data-src', 'data-roof', 'data-lb', 'poster']
EN_LINK_RELS = ('canonical', 'about', 'terms-of-service', 'privacy-policy')


# ---------------------------------------------------------------- DeepL
def deepl(path, data=None, method='POST', form=True):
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
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
        return json.loads(raw) if raw else {}


def glossary_id():
    """Crea (o reutiliza) el glosario ES→EN de DeepL a partir de i18n/glossary.tsv."""
    tsv = (ROOT / 'i18n' / 'glossary.tsv').read_text('utf-8').strip()
    h = 'glossary:' + hashlib.sha1(tsv.encode()).hexdigest()
    gid = cache.get(h)
    if gid:
        try:
            deepl('/glossaries/' + gid, method='GET'); return gid
        except Exception:
            pass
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
        if not t.strip():
            out[i] = t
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
    s = re.sub(r'<p\b[^>]*\blang="en"[^>]*>.*?</p>', sub, s, flags=re.S)
    return s


def unkeep(s, store):
    for i, v in enumerate(store):
        tag = f'<x-keep data-k="{i}"></x-keep>'
        if tag not in s:
            raise SystemExit(f'DeepL perdió un marcador ({tag}); revisa la página.')
        s = s.replace(tag, v)
    return s


def chunks(body):
    """Parte el <body> en bloques de primer nivel (cada sección se cachea por separado)."""
    parts = re.split(r'(?m)^(?=<(?:section|footer|dialog|header|div|main|/main|a|h1|h2|p|ul|ol|address)\b)', body)
    return [p for p in parts if p]


def en_url(v, page_map):
    if v.startswith(SITE):
        path = v[len(SITE):].split('#')[0]
        if path in ('', 'index.html') or path in page_map:
            return SITE + 'en/' + ('' if path in ('', 'index.html') else path)
        return v
    if not v or re.match(r'^(https?:|//|#|mailto:|tel:|data:|javascript:|/)', v):
        return v
    path = v.split('#')[0].split('?')[0]
    if v in ('./', '.') or path in page_map:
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
    body = ''.join(translate(parts, html_mode=True))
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
    out = ROOT / 'en' / page
    out.parent.mkdir(exist_ok=True)
    out.write_text(s, 'utf-8')
    print('ok', 'en/' + page)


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
        return {x: fix(re.sub(r'<x-keep data-v="(\w+)"></x-keep>', r'{\1}', r)) for x, r in zip(lst, res)}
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
            CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True) + '\n', 'utf-8')
    print(f"DeepL: {stats['chars']} caracteres nuevos, {stats['cached']} desde caché" + (' (dry-run)' if DRY else ''))
