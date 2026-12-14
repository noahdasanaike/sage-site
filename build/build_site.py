"""Build sage-elections.com: the home page plus one page per country.

Inputs (all in this repo):
  src/home.html             home page template (the SAGE page)
  src/country_meta.json     unit type, sources and notes per country (build/collect_meta.py)
  data/sage_coverage.json   one row per contest (from the coverage build)
  data/sage_downloads.json  download paths and sizes (from build_final.py)
The changelog on each country page is the entries of the changelog in src/home.html that name the country.
Outputs: index.html, style.css, <slug>/index.html, sitemap.xml, robots.txt, 404.html.

Usage: python build/build_site.py
"""
import datetime, html, json, os, re, unicodedata

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SITE = 'https://sage-elections.com'
OLD = 'https://noahdasanaike.github.io'
# Countries with a page that lists their sources in more detail than the codebook does.
SOURCE_PAGES = {
    'United States of America': (
        '/united-states-of-america/sources/',
        'For every state and year, I list the result document that the votes were taken from, the source of that '
        'document, and the boundary layer of each unit on'),
}
EXPLORER = f'{OLD}/explore/'
GCS = 'https://storage.googleapis.com/sage-archive'
PAPER = 'https://www.nature.com/articles/s41597-026-07869-x'
DOI = 'https://doi.org/10.7910/DVN/YGJR1L'
TODAY = datetime.date.today().isoformat()
E = html.escape


def rd(p):
    return open(os.path.join(ROOT, p), encoding='utf-8').read()


def wr(p, s):
    p = os.path.join(ROOT, p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8', newline='\n').write(s)


def slug(name):
    s = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def fmt_bytes(b):
    if not b:
        return ''
    if b < 1e6:
        return f'{max(1, round(b / 1e3))} KB'
    if b < 1e9:
        return f'{b / 1e6:.1f} MB' if b < 1e7 else f'{round(b / 1e6)} MB'
    return f'{b / 1e9:.1f} GB'


def gcs_url(path):
    from urllib.parse import quote
    return GCS + '/' + '/'.join(quote(seg) for seg in path.split('/'))


def unit_phrase(unit):
    """'Polling Station' -> 'polling station'; mixed descriptions -> first unit."""
    u = re.split(r'[(,]', unit)[0].strip()
    return u.lower() if u else 'smallest unit'


def plural(w):
    if w.endswith('y') and not w.endswith(('ay', 'ey', 'oy')):
        return w[:-1] + 'ies'
    if w.endswith(('s', 'x')):
        return w + 'es'
    return w + 's'


def type_word(t):
    """'Local Elections (mayor)' -> 'local'; 'Legislative (lower house)' -> 'legislative';
    names of bodies such as 'European Parliament' keep their capitals."""
    w = re.sub(r' Elections?$', '', t.split(' (')[0])
    generic = {'Legislative', 'Presidential', 'Vice Presidential', 'Primary', 'Referendum', 'Popular initiative',
               'Local', 'Regional', 'Regional Parliament'}
    return w.lower() if w in generic else w


def year_list(ys):
    """A list in prose, with the serial comma: '2019', '2019 and 2024', '2014, 2019, and 2024'."""
    ys = [str(y) for y in ys]
    if len(ys) == 1:
        return ys[0]
    if len(ys) == 2:
        return ys[0] + ' and ' + ys[1]
    return ', '.join(ys[:-1]) + ', and ' + ys[-1]


# ---------------------------------------------------------------- data
cov = json.loads(rd('data/sage_coverage.json'))
ci = {c: i for i, c in enumerate(cov['columns'])}
contests = {}
for r in cov['rows']:
    contests.setdefault(r[ci['country']], []).append({c: r[i] for c, i in ci.items()})
meta = json.loads(rd('src/country_meta.json'))
downloads = json.loads(rd('data/sage_downloads.json')) if os.path.exists(os.path.join(ROOT, 'data/sage_downloads.json')) else {}
admin_dl = json.loads(rd('data/sage_admin_downloads.json')) if os.path.exists(os.path.join(ROOT, 'data/sage_admin_downloads.json')) else {}
addons = json.loads(rd('data/sage_addons.json')) if os.path.exists(os.path.join(ROOT, 'data/sage_addons.json')) else {}
countries = sorted(contests)
N = len(countries)

# ---------------------------------------------------------------- style.css
home = rd('src/home.html')
style = re.search(r'<style>(.*?)</style>', home, re.S).group(1)
style += """
        /* country pages */
        .crumbs { font-size: 0.9em; margin-bottom: 1em; }
        .facts { color: #444; }
        .country-index { columns: 3 12em; column-gap: 2em; line-height: 1.7; margin: 0.5em 0 1.5em; }
        .country-index a { color: #333; }
        .country-index a:hover { color: #750014; }
        table.plain { border-collapse: collapse; width: 100%; font-size: 0.88em; margin: 0.5em 0 1em; }
        table.plain th { text-align: left; background: #f9f9f9; white-space: nowrap; }
        table.plain th, table.plain td { padding: 4px 8px; border-bottom: 1px solid #f0f0f0; }
        table.plain td.num, table.plain th.num { text-align: right; font-variant-numeric: tabular-nums; }
        .table-scroll { overflow-x: auto; }
        .dl-size { color: #888; }
        td .dl { white-space: nowrap; margin-right: 6px; }
        ul.changelog { padding-left: 1.1em; }
        ul.changelog li { margin-bottom: 0.6em; }
        .cl-ver { display: block; color: #888; font-size: 0.85em; }
"""
wr('style.css', style)

# ---------------------------------------------------------------- home page
# Static rows for the countries table, so the page links exist without JavaScript;
# the script in the page replaces them with the sortable, expandable version.
static_rows = []
for c in countries:
    ys = sorted({r['year'] for r in contests[c]})
    span = f'{ys[0]}&ndash;{ys[-1]}' if len(ys) > 1 else f'{ys[0]}'
    static_rows.append(f'                <tr><td><a class="cov-page" href="/{slug(c)}/">{E(c)}</a></td>'
                       f'<td>{span}</td><td class="num">{len(ys)}</td><td></td><td></td><td></td>'
                       f'<td class="page-cell"><a class="page-btn" href="/{slug(c)}/"><span class="pb-long">country </span>page &rarr;</a></td></tr>')
h = home
h = re.sub(r'<title>.*?</title>',
           f'<title>Polling station election results for {N} countries | SAGE</title>', h, flags=re.S)
h = re.sub(r'<meta name="description"\s+content="[^"]*"\s*/>',
           f'<meta name="description" content="Free, geocoded election results at the polling station or the '
           f'smallest published unit for {N} countries from 1948 to 2026, with boundaries. The results can be '
           f'downloaded as CSV, GeoPackage, Parquet, or R files, or loaded with the R and Python packages." />\n'
           f'    <link rel="canonical" href="{SITE}/" />', h, count=1)
h = h.replace('"url": "https://noahdasanaike.github.io/sage.html"', f'"url": "{SITE}/"')
h = h.replace('href="index.html"', f'href="{OLD}/"')
h = h.replace('href="posts/', f'href="{OLD}/posts/').replace('href="usa-precincts/', f'href="{OLD}/usa-precincts/')
h = h.replace('const EXPLORER_URL = "explore/";', f'const EXPLORER_URL = "{EXPLORER}";')
anchor = '<tbody id="coverage-body"></tbody>'
assert h.count(anchor) == 1
h = h.replace(anchor, '<tbody id="coverage-body">\n' + '\n'.join(static_rows) + '\n            </tbody>')
# anchor for the country pages' "full changelog" link
assert '<div class="version-section">' in h
h = h.replace('<div class="version-section">', '<div class="version-section" id="changelog">', 1)
# newest year first in the expanded country rows
old_rows = '            rows.forEach(r => {\n                const first = r.year !== prev;'
assert h.count(old_rows) == 1
h = h.replace(old_rows, '            rows.slice().sort((a, b) => b.year - a.year).forEach(r => {\n'
                        '                const first = r.year !== prev;')
wr('index.html', h)

# ---------------------------------------------------------------- changelog
def _text(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()


def _squash(s):
    return re.sub(r'\s+', ' ', s).strip()


def parse_changelog(src):
    """[(release label, entry html, entry text)], newest first, from the release sections of home.html."""
    out = []
    for title, date, body in re.findall(
            r'<h3 class="version-title">(.*?)</h3>\s*<span class="version-date">(.*?)</span>.*?'
            r'<div id="changelog-[^"]*" class="abstract-content">(.*?)</div>', src, re.S):
        title, date = _squash(title).replace('Release ', ''), _squash(date)
        lis = re.findall(r'<li>(.*?)</li>', body, re.S)
        if lis:
            out += [(f'{title}, {date}', _squash(li), _text(li)) for li in lis]
            continue
        para = re.search(r'<p class="abstract-text">(.*?)</p>', body, re.S).group(1)
        if '<br>' in para:  # earlier releases: <strong>v0.89 (date):</strong> text<br>
            for line in para.split('<br>'):
                m = re.match(r'\s*<strong>(.*?)\s*\((.*?)\):</strong>(.*)', line, re.S)
                if m:
                    out.append((f'{_squash(m.group(1))}, {_squash(m.group(2))}', _squash(m.group(3)), _text(m.group(3))))
        else:  # one paragraph of clauses separated by semicolons
            for part in _squash(para).rstrip('.').split(';'):
                part = part.strip()
                part = part[:1].upper() + part[1:]
                out.append((f'{title}, {date}', part, _text(part)))
    return out


CHANGELOG = parse_changelog(home)
assert CHANGELOG, 'no changelog entries found in src/home.html'

# The country pages use the full public change log (CHANGELOG.md of the sage repo), not the release summaries on
# the home page: the summaries name few countries, so most per-country changes were missing (Armenia showed one entry
# of seven). A copy is kept in data/ so the build does not depend on G:.
CHANGELOG_URL = 'https://github.com/noahdasanaike/sage/blob/main/CHANGELOG.md'
_cl_src = 'G:/sage/CHANGELOG.md'
_cl_copy = os.path.join(ROOT, 'data', 'sage_CHANGELOG.md')
if os.path.exists(_cl_src):
    with open(_cl_src, encoding='utf-8') as _f, open(_cl_copy, 'w', encoding='utf-8', newline='\n') as _g:
        _g.write(_f.read())


def _md_inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'<a href="\2">\1</a>', s)
    return s


def parse_changelog_md(path):
    """[(release label, entry html, entry text, tag)] from CHANGELOG.md: every bullet under each '## vX (date)'."""
    out, label = [], None
    for line in open(path, encoding='utf-8'):
        m = re.match(r'##\s+(v[\d.]+)\s*\((.*?)\)', line)
        if m:
            label = f'{m.group(1)}, {m.group(2)}'
            continue
        m = re.match(r'\s*[-*]\s+(.*\S)', line)
        if m and label:
            body = m.group(1)
            t = re.match(r'\*\*(.+?)\*\*:?', body)
            out.append((label, _md_inline(body), _text(_md_inline(body)), t.group(1).strip() if t else ''))
    return out


CHANGELOG_MD = parse_changelog_md(_cl_copy) if os.path.exists(_cl_copy) else []

# Other names an entry may use for a country; each is matched as a whole word.
CL_ALIASES = {
    'United States of America': ['United States', 'USA', 'US', 'Alaska', 'Arizona'],
    'United Kingdom': ['UK', 'British', 'Northern Ireland', 'Northern Irish'],
    'Czechia': ['Czech'], 'Kyrgyzstan': ['Kyrgyz'], 'Cabo Verde': ['Cape Verde'],
    'Ivory Coast': ["Côte d'Ivoire"], 'Timor-Leste': ['East Timor'],
    'Democratic Republic of the Congo': ['DRC', 'DR Congo'],
    'Iran': ['Iranian'], 'Moldova': ['Moldovan'], 'Malawi': ['Malawian'], 'Brazil': ['Brazilian'],
    'Finland': ['Finnish'], 'Estonia': ['Estonian'], 'Croatia': ['Croatian'], 'Denmark': ['Danish'],
    'Iceland': ['Icelandic'], 'Hungary': ['Hungarian'], 'Spain': ['Spanish'], 'Australia': ['Australian'],
    'Austria': ['Austrian'], 'Lithuania': ['Lithuanian'], 'Romania': ['Romanian'], 'Slovakia': ['Slovak'],
    'Russia': ['Russian'], 'Greece': ['Greek'], 'Portugal': ['Portuguese'], 'France': ['French'],
    'South Korea': ['South Korean'],
}
# Mentions that are not about the country (a US state, a place where something had wrongly been put).
CL_NOT = {
    'Georgia': [r'Arizona and Georgia'],
    'Indonesia': [r'placed in Indonesia'],
    'Ireland': [r'Northern Ireland'],
}


def changelog_for(c):
    """Entries of the full change log that name the country (or an alias); 'All countries' entries are left out."""
    pat = re.compile(r'\b(?:' + '|'.join(re.escape(x) for x in [c] + CL_ALIASES.get(c, [])) + r')\b')
    if CHANGELOG_MD:
        hits = []
        for label, entry, txt, tag in CHANGELOG_MD:
            if tag.lower() == 'all countries':
                continue  # owner 12-14: country pages list only entries about the country
            for x in CL_NOT.get(c, []):
                txt = re.sub(x, '', txt)
            if pat.search(txt):
                hits.append((label, entry))
        return hits
    hits = []
    for label, entry, txt in CHANGELOG:
        for x in CL_NOT.get(c, []):
            txt = re.sub(x, '', txt)
        if pat.search(txt):
            hits.append((label, entry))
    return hits


# ---------------------------------------------------------------- country pages
ALSO_CITE = {'Brazil', 'Afghanistan', 'Pakistan', 'Uganda', 'United States of America', 'Malaysia', 'Mexico',
             'Papua New Guinea', 'Solomon Islands', 'Russia', 'South Africa', 'Ghana', 'Zambia', 'Botswana',
             'Belgium', 'Democratic Republic of the Congo', 'Myanmar', 'Uruguay'}
CITE = ('Dasanaike, Noah. &ldquo;The Small-Area Global Elections (SAGE) Dataset.&rdquo; '
        '<em>Scientific Data</em> (2026).')


def dl_cell(f, label):
    if not f or not f.get('path'):
        return ''
    size = f' <span class="dl-size">{fmt_bytes(f.get("bytes"))}</span>' if f.get('bytes') else ''
    tgt = ' target="_blank" rel="noopener"' if f['path'].endswith('.pdf') else ''
    return f'<a class="dl" href="{gcs_url(f["path"])}"{tgt}>[{label}{size}]</a>'


def merge_vote_types(rows):
    """One row per year, election type and round, as in home.html's mergeVoteTypes():
    contests that differ only in special_type are shown together, with the units,
    located share and votes of the largest of them."""
    by = {}
    for r in rows:
        k = (r['year'], r['election_type'], r['round'])
        cur = by.get(k)
        if cur is None:
            by[k] = dict(r)
            continue
        if (r['units'] or 0) > (cur['units'] or 0):
            cur['units'], cur['share_located'] = r['units'], r['share_located']
        cur['votes'] = max(cur['votes'] or 0, r['votes'] or 0)
        cur['polygons'] = cur['polygons'] or r['polygons']
    return list(by.values())


def country_page(c):
    rows = sorted(merge_vote_types(contests[c]), key=lambda r: (-r['year'], str(r['election_type']), r['round'] or 0))
    m = meta.get(c, {})
    unit_raw = m.get('unit', '')
    unit = unit_phrase(unit_raw)
    years = sorted({r['year'] for r in rows})
    y0, y1 = years[0], years[-1]
    span = f'{y0}&ndash;{y1}' if y0 != y1 else f'{y0}'
    span_txt = f'{y0} to {y1}' if y0 != y1 else f'{y0}'
    types = sorted({r['election_type'] for r in rows if r['election_type']})
    type_words = sorted({type_word(t) for t in types}, key=str.lower)
    last = [r for r in rows if r['year'] == y1]
    top = max(last, key=lambda r: r['units'])
    poly_years = sorted({r['year'] for r in rows if r['polygons']})
    iso3 = rows[0]['iso3'] or ''

    # prose
    the = 'the ' if c.startswith(('United', 'Democratic Republic', 'Netherlands', 'Philippines', 'Gambia',
                                   'Dominican Republic', 'Maldives', 'Seychelles', 'Solomon', 'Isle of Man')) else ''
    s1 = (f'SAGE contains {year_list(type_words)} election results for {the}{c} '
          f'{"from " + str(y0) + "." if len(years) == 1 else "from " + str(len(years)) + " elections between " + str(y0) + " and " + str(y1) + ". These elections were held in " + year_list(years) + "."}')
    s2 = f'The smallest unit in the data is the {unit}.' if unit_raw and ',' not in unit_raw else (
        f'The smallest unit in the data is the {unit_raw.lower()}.' if unit_raw else '')
    pct = round(100 * top['share_located']) if top['share_located'] is not None else None
    unit_pl = plural(unit) if unit_raw and ',' not in unit_raw else 'units'
    s3 = (f'The {y1} election contains {top["units"]:,} {unit_pl}.'
          + (f' Of these {unit_pl}, {pct}% have a location.' if pct else ''))
    if len(poly_years) == len(years):
        s4 = 'Unit boundaries are available for each election.'
    elif poly_years:
        s4 = f'Unit boundaries are available for {year_list(poly_years)}.'
    else:
        s4 = 'Unit boundaries are not available for any election in this country.'
    summary = ' '.join(x for x in (s1, s2, s3, s4) if x)

    title_unit = unit if unit_raw else 'smallest unit'
    title = f'{c} election results by {title_unit}, {span_txt} | SAGE'
    desc = (f'{c} {year_list(type_words)} election results by {title_unit} for {year_list(years)}, '
            f'geocoded{" and with boundaries" if poly_years else ""}. The results are free to download as CSV, '
            f'GeoPackage, Parquet, or R files.')

    # elections table
    trs = []
    prev = None
    for r in rows:
        first = r['year'] != prev
        explore = f'{EXPLORER}#c={E(c)}&amp;y={r["year"]}'
        map_link = '<a href="' + explore + '">[map]</a>'
        trs.append(
            f'<tr><td>{r["year"] if first else ""}</td><td>{E(r["election_type"] or "")}</td>'
            f'<td class="num">{r["round"] or ""}</td>'
            f'<td class="num">{r["units"]:,}</td>'
            f'<td class="num">{"" if r["share_located"] is None else str(round(100 * r["share_located"])) + "%"}</td>'
            f'<td class="num">{"" if r["votes"] is None else format(r["votes"], ",")}</td>'
            f'<td>{"yes" if r["polygons"] else ""}</td>'
            f'<td>{map_link if first else ""}</td></tr>')
        prev = r['year']
    elections = '\n'.join(trs)

    # downloads
    d = downloads.get(c)
    if d:
        alls = ' '.join(x for x in (dl_cell(d['all'].get(k), k) for k in ('csv', 'gpkg', 'parquet', 'rds', 'codebook')) if x)
        yrs = '\n'.join(
            f'<tr><td>{y}</td><td>' + ' '.join(x for x in (dl_cell(d['years'][y].get(k), k) for k in ('csv', 'gpkg', 'parquet')) if x)
            + '</td></tr>' for y in sorted(d['years'], reverse=True))
        dl_html = (f'<p><strong>All years:</strong> {alls}</p>\n'
                   f'<div class="table-scroll"><table class="plain"><thead><tr><th>Year</th><th>Downloads</th></tr></thead>'
                   f'<tbody>\n{yrs}\n</tbody></table></div>')
    else:
        dl_html = f'<p>See the <a href="/#download">download section</a> on the main page.</p>'
    # results added up within administrative areas
    a = admin_dl.get(c) or {}
    if a:
        order = ['gadm1', 'gadm2', 'gadm3', 'gadm4', 'gadm5', 'nuts1', 'nuts2', 'nuts3', 'us_county']
        cells = ' '.join(dl_cell({'path': a[lv]['path'], 'bytes': a[lv]['bytes']},
                                 f'{a[lv]["label"].lower()} csv') for lv in order if lv in a)
        area_sets = (['GADM 4.1'] + (['Eurostat NUTS'] if any(k.startswith('nuts') for k in a) else [])
                     + (['U.S. counties'] if 'us_county' in a else []))
        dl_html += (f'\n    <p><strong>By area:</strong> {cells}</p>\n'
                    f'    <p class="facts" style="font-size:0.9em;">These files contain the same results, added up '
                    f'within administrative areas ({year_list(area_sets)}), with all years in one file per level. '
                    f'You can also <a href="{EXPLORER}#c={E(c)}&amp;a={next(lv for lv in order if lv in a)}">display '
                    f'these results on the map</a>.</p>')
    # optional add-on files (finer geography); they do not change the main data
    ad = addons.get(c) or []
    if ad:
        items = ''.join(
            f'<li><strong>{E(x["label"])}</strong>: {E(x["text"])} '
            + dl_cell({'path': x['path'], 'bytes': x['bytes']}, 'parquet')
            + f' <a href="{gcs_url(x["readme"])}" target="_blank" rel="noopener">readme</a></li>' for x in ad)
        dl_html += (f'\n    <h3 id="addons">Optional geography (add-ons)</h3>\n'
                    f'    <p>The main download places units as described above. These optional files add other '
                    f'geography for some units: finer polling-station geography, or the coarser areas an earlier '
                    f'release used. They do not change the main data: each has the same NAME columns as the main '
                    f'data, so you join it to the results yourself. The readme for each file lists its coverage, '
                    f'columns and join keys.</p>\n'
                    f'    <ul>{items}</ul>')

    sources = m.get('sources', [])
    notes = m.get('notes', [])
    src_html = ('<h2>Sources</h2>\n<ul>' + ''.join(f'<li>{E(s)}</li>' for s in sources) + '</ul>') if sources else ''
    if c in SOURCE_PAGES:
        href, text = SOURCE_PAGES[c]
        src_html += f'\n<p>{text} <a href="{href}">this page</a>.</p>'
    notes_html = ('<h2>Notes</h2>\n<ul>' + ''.join(f'<li>{E(n)}</li>' for n in notes) + '</ul>') if notes else ''

    ld = {
        '@context': 'https://schema.org/', '@type': 'Dataset',
        'name': f'{c} election results by {title_unit}, {span_txt} (SAGE)',
        'description': desc + ' Part of the Small-Area Global Elections (SAGE) Dataset.',
        'url': f'{SITE}/{slug(c)}/',
        'keywords': ['elections', 'election results', 'polling stations', c, f'{c} elections', 'geocoded'],
        'license': 'https://creativecommons.org/licenses/by/4.0/', 'isAccessibleForFree': True,
        'creator': {'@type': 'Person', 'name': 'Noah Dasanaike'},
        'isPartOf': {'@type': 'Dataset', 'name': 'The Small-Area Global Elections (SAGE) Dataset', 'url': f'{SITE}/',
                     'identifier': DOI},
        'temporalCoverage': f'{y0}/{y1}',
        'spatialCoverage': {'@type': 'Place', 'name': c},
        'citation': 'Dasanaike, Noah. "The Small-Area Global Elections (SAGE) Dataset." Scientific Data (2026).',
    }
    if d:
        dist = []
        for k, fmt in (('csv', 'application/zip'), ('gpkg', 'application/zip'), ('parquet', 'application/zip')):
            f = d['all'].get(k)
            if f and f.get('path'):
                dist.append({'@type': 'DataDownload', 'encodingFormat': fmt, 'name': f'{k}, all years',
                             'contentUrl': gcs_url(f['path'])})
        ld['distribution'] = dist

    also_cite = ('<p>Some of these data are drawn from the collections of other researchers. For these sources, see '
                 'the <a href="/#attribution">Please also cite</a> section.</p>') if c in ALSO_CITE else ''
    cl = changelog_for(c)
    if cl:
        cl_html = (f'<h2 id="changelog">Changelog</h2>\n    <p>The changes to the {E(c)} data in each release are '
                   f'listed below. These entries are drawn from the '
                   f'<a href="{CHANGELOG_URL if CHANGELOG_MD else "/#changelog"}">full changelog</a>.</p>\n'
                   f'    <ul class="changelog">'
                   + ''.join(f'<li><span class="cl-ver">{lab}</span>{ent}</li>' for lab, ent in cl) + '</ul>')
    else:
        cl_html = (f'<h2 id="changelog">Changelog</h2>\n    <p>No change to the {E(c)} data has been recorded in any '
                   f'release. See the <a href="/#changelog">full changelog</a>.</p>')
    i = countries.index(c)
    prev_c, next_c = countries[i - 1], countries[(i + 1) % N]
    page = f"""<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{E(title)}</title>
    <meta name="description" content="{E(desc)}" />
    <link rel="canonical" href="{SITE}/{slug(c)}/" />
    <link rel="stylesheet" href="/style.css" />
    <script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=1)}
    </script>
</head>

<body>
    <div class="crumbs"><a href="/">SAGE</a> &rsaquo; <a href="/#countries">Countries</a> &rsaquo; {E(c)}</div>

    <header>
        <h1>{E(c)}: election results by {E(title_unit)}</h1>
        <p class="facts">{span} &middot; {len(years)} election{"s" if len(years) != 1 else ""}
            {"&middot; " + E(iso3) if iso3 else ""}</p>
    </header>

    <p>{summary}</p>

    <p class="toplinks">
        [<a href="{EXPLORER}#c={E(c)}">explore on the map</a>]
        [<a href="#download">download</a>]
        [<a href="{gcs_url(d['all']['codebook']['path']) if d and d['all'].get('codebook') else GCS + '/codebook.pdf'}" target="_blank" rel="noopener">codebook</a>]
        [<a href="/">all {N} countries</a>]
    </p>

    <h2>Elections</h2>
    <p>Units are the smallest units in the data. Located units are the units that have coordinates.
        A year with several rows contains several contests or votes. Before you add up the votes for such a year,
        filter on the contest.</p>
    <div class="table-scroll">
        <table class="plain">
            <thead>
                <tr><th>Year</th><th>Election type</th><th class="num">Round</th>
                    <th class="num">Units</th><th class="num">% located</th><th class="num">Votes</th>
                    <th>Polygons</th><th></th></tr>
            </thead>
            <tbody>
{elections}
            </tbody>
        </table>
    </div>

    <h2 id="download">Download</h2>
    <p>The <strong>csv</strong> download can be opened in Excel, Stata, R, or Python. The <strong>gpkg</strong>
        download contains the unit boundaries for use in QGIS, ArcGIS, R, or Python. The <strong>parquet</strong>
        download contains the vote rows as Parquet. The <strong>rds</strong> download is the native R
        <code>sf</code> object. Each ZIP archive contains a README with the definitions of the columns.</p>
    {dl_html}

    <p>To load the data in R or Python:</p>
    <pre>R:      install.packages("sage")
        sage::sage_load("{E(c)}", years = {y1})

Python: import sage
        sage.sage_load("{E(c)}", years=[{y1}])</pre>

    {src_html}
    {notes_html}

    {cl_html}

    <h2>Citation</h2>
    <p>{CITE} <a href="{PAPER}">Paper</a> &middot; <a href="{DOI}">Harvard Dataverse</a></p>
    <p>Please do not redistribute without attribution.</p>
    {also_cite}

    <p class="crumbs" style="margin-top:2em;">
        &larr; <a href="/{slug(prev_c)}/">{E(prev_c)}</a> &middot; <a href="/">All countries</a> &middot;
        <a href="/{slug(next_c)}/">{E(next_c)}</a> &rarr;
    </p>
</body>

</html>
"""
    wr(f'{slug(c)}/index.html', page)


for c in countries:
    country_page(c)

# Pages kept as hand-written sources in src/ and copied as they are.
wr('united-states-of-america/sources/index.html', rd('src/usa_sources.html'))

# ---------------------------------------------------------------- sitemap, robots, 404, CNAME
urls = ([f'{SITE}/'] + [f'{SITE}/{slug(c)}/' for c in countries]
        + [f'{SITE}/united-states-of-america/sources/'])
wr('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
   + ''.join(f'  <url><loc>{u}</loc><lastmod>{TODAY}</lastmod></url>\n' for u in urls) + '</urlset>\n')
wr('robots.txt', f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
wr('CNAME', 'sage-elections.com\n')
wr('.nojekyll', '')
wr('404.html', f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Page not found | SAGE</title><link rel="stylesheet" href="/style.css" /></head>
<body><h1>Page not found</h1><p><a href="/">Go to the SAGE home page</a>, on which all {N} countries are listed.</p></body></html>
""")
print(f'built index + {N} country pages; downloads for {len(downloads)} countries')
