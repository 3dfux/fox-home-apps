"""Install immutable, separately verified scene packs; never import executable files."""
import hashlib
import struct
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path
from updater import locked, no_symlink, sha

W,H=984,930
SEASONS=('winter','spring','summer','autumn')
MAX_PASSES=192
MAX_BYTES=128*1024**2
def check_v4(m):
    def require(v):
        if not v:raise ValueError('Invalid relight-v4 manifest')
    def integer(v):return type(v) is int
    def vec(v,n):return isinstance(v,list) and len(v)==n and all(integer(x) for x in v)
    def rgbopt(p):
        for k,lo,hi in [('gain',0,2),('gamma',.1,4),('default_kelvin',1800,9000)]:
            if k in p:require(type(p[k]) in (int,float) and lo<=p[k]<=hi)
    require(isinstance(m,dict) and m.get('schema')==2 and m.get('layout')=='relight-v4' and m.get('tile_size')==[W,H] and m.get('padding')==2)
    passes=m.get('passes');require(isinstance(passes,list) and 1<=len(passes)<=MAX_PASSES)
    ids=set()
    for p in passes:
        require(isinstance(p,dict) and set(p)<={'id','label','category','color_mode','intensity_mode','gain','gamma','default_kelvin'})
        k=p.get('id');require(isinstance(k,str) and re.fullmatch('[a-z][a-z0-9_]{0,39}',k) and k not in ids and k not in ('constructor','prototype'))
        ids.add(k);require(isinstance(p.get('label'),str) and 1<=len(p['label'])<=80 and not any(ord(c)<32 for c in p['label']))
        require(p.get('category') in ('light','outdoor','christmas') and p.get('color_mode') in ('rgb','kelvin','baked') and p.get('intensity_mode','dimmable') in ('binary','dimmable'))
        rgbopt(p)
    aliases=m.get('season_assets');require(isinstance(aliases,dict) and all(k in SEASONS and v in SEASONS for k,v in aliases.items()))
    if 'anchors' in m:
        a=m['anchors'];require(isinstance(a,dict) and set(a)=={'leftTop','rightTop','leftBottom','rightBottom'} and all(isinstance(p,list) and len(p)==2 and all(type(x) in (float,int) and 0<=x<=1 for x in p) for p in a.values()))
    seasons=m.get('seasons');require(isinstance(seasons,dict) and set(seasons)=={aliases.get(s,s) for s in SEASONS})
    for s in seasons.values():
        require(isinstance(s,dict) and vec(s.get('size'),2) and integer(s.get('pages')))
        w,h=s['size'];n=s['pages'];require(1<=n<=16 and 1<=w<=4096 and 1<=h<=4096 and w*h*n*4+W*H*4+512*512*4<=MAX_BYTES)
        tiles=s.get('tiles');require(isinstance(tiles,list) and len(tiles)==len(passes)+2)
        used=[[] for _ in range(n)]
        for i,t in enumerate(tiles):
            if t is None:require(i>=2);continue
            require(isinstance(t,dict) and vec(t.get('source'),4) and vec(t.get('atlas'),4) and integer(t.get('page')))
            x,y,rw,rh=t['source'];ax,ay,aw,ah=t['atlas'];pg=t['page']
            require(rw>0 and rh>0 and (rw,rh)==(aw,ah) and 0<=x<=W-rw and 0<=y<=H-rh and 2<=ax<=w-rw-2 and 2<=ay<=h-rh-2 and 0<=pg<n)
            if i<2:require(t['source']==[0,0,W,H])
            rect=(ax-2,ay-2,ax+rw+2,ay+rh+2)
            require(not any(rect[0]<b[2] and rect[2]>b[0] and rect[1]<b[3] and rect[3]>b[1] for b in used[pg]))
            used[pg].append(rect)
        require(all(used))
    return m

def expected_v4(m):
    check_v4(m)
    result={'scene-manifest.json':None,'relight-v4/AgX-64.png':(512,512)}
    for season,p in m['seasons'].items():
        result.update({f'{season}-{t}.webp':None for t in ('day','night')})
        result[f'relight-v4/{season}-coverage.png']=(W,H)
        result.update({f'relight-v4/{season}-atlas-{i}.png':tuple(p['size']) for i in range(p['pages'])})
    return result

def png_size(b):
    if len(b)<33 or b[:8]!=b'\x89PNG\r\n\x1a\n' or b[12:16]!=b'IHDR' or b[24:26]!=bytes((8,2)):raise ValueError('Expected RGB8 PNG')
    return struct.unpack('>II',b[16:24])

LIMIT = 64 * 1024 * 1024
BASE = 'www/fox-home/house/'
SCENE = re.compile(r'[a-z0-9][a-z0-9-]{0,62}-v[0-9]{1,6}')
SEASONS = ('summer', 'winter', 'spring', 'autumn')
def asset_names(seasons):
    return {'scene-manifest.json', 'relight-v3/AgX-64.png'} | {
        f'{s}-{t}.webp' for s in seasons for t in ('day','night')
    } | {f'relight-v3/{s}-{t}.png' for s in seasons for t in ('atlas','coverage','christmas')}
ASSETS = asset_names(('summer','winter'))  # legacy two-season packs
ALL_ASSETS = asset_names(SEASONS)
NOTES = {'GEOMETRY-NOTES.md', 'UPDATE.md', 'SHA256SUMS'}

def validate(path, digest):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', digest) or path.stat().st_size > LIMIT or sha(path.read_bytes()) != digest.lower():
        raise ValueError('Scene ZIP SHA-256 mismatch/size')
    with zipfile.ZipFile(path) as z:
        members = z.infolist()
        names = {i.filename for i in members}
        if len(members) != len(names) or len(members) > 96 or sum(i.file_size for i in members) > LIMIT:
            raise ValueError('Invalid scene ZIP size/member list')
        if any(i.is_dir() or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG) for i in members):
            raise ValueError('Invalid scene member type')
        ids = {n[len(BASE):].split('/')[0] for n in names if n.startswith(BASE)}
        if len(ids) != 1 or not SCENE.fullmatch(next(iter(ids))):
            raise ValueError('Expected one versioned house scene')
        scene = ids.pop()
        prefix = BASE + scene + '/'
        allowed = {prefix + a for a in ALL_ASSETS}
        allowed |= {prefix + a for a in ('relight-v4/AgX-64.png',)}
        allowed |= {prefix + f'relight-v4/{s}-coverage.png' for s in SEASONS}
        allowed |= {prefix + f'relight-v4/{s}-atlas-{i}.png' for s in SEASONS for i in range(16)}
        starters = {n for n in names if re.fullmatch(r'[a-z0-9-]+-card\.yaml', n)}
        if len(starters) > 1 or prefix+'scene-manifest.json' not in names or 'SHA256SUMS' not in names or names - allowed - NOTES - starters:
            raise ValueError('Unexpected or missing scene files')
        data = {n: z.read(n) for n in names}
    sums = {}
    for line in data.pop('SHA256SUMS').decode('utf-8').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  (.+)', line)
        if not match or match[2] in sums:
            raise ValueError('Invalid scene checksum list')
        sums[match[2]] = match[1]
    if set(sums) != set(data) or any(sha(v) != sums[k] for k, v in data.items()):
        raise ValueError('Scene member checksum mismatch')
    manifest = json.loads(data[prefix+'scene-manifest.json'])
    if isinstance(manifest,dict) and manifest.get('layout')=='relight-v4':
        sizes=expected_v4(manifest)
        expected={prefix+a for a in sizes}
        if not expected <= names or names-expected-NOTES-starters:raise ValueError('Unexpected or missing v4 assets')
        assets={n:data[prefix+n] for n in sizes}
        for n,size in sizes.items():
            b=assets[n]
            if size is not None and png_size(b)!=size:raise ValueError('Invalid v4 texture size')
            if n.endswith('.webp') and not (b[:4]==b'RIFF' and b[8:12]==b'WEBP'):raise ValueError('Invalid WebP')
        starter=data[next(iter(starters))].decode('utf-8') if starters else ''
        if len(starter)>32768:raise ValueError('Starter configuration too large')
        return scene,assets,starter
    if not isinstance(manifest, dict) or manifest.get('schema') != 1 or manifest.get('layout') != 'relight-v3':
        raise ValueError('Unsupported scene manifest')
    # Older packs omit metadata and always carry summer/winter. Explicit alias map
    # (including {}) describes the exact set of required season images.
    aliases = manifest.get('season_assets')
    if 'season_assets' in manifest:
        if not isinstance(aliases,dict) or any(k not in SEASONS or v not in SEASONS for k,v in aliases.items()):
            raise ValueError('Invalid season aliases')
        seasons = {aliases.get(s,s) for s in SEASONS}
    else:
        seasons = {'summer','winter'}
    expected = {prefix+a for a in asset_names(seasons)}
    if not expected <= names or names - expected - NOTES - starters:
        raise ValueError('Unexpected or missing season assets')
    assets = {n[len(prefix):]: data[n] for n in expected}
    christmas = manifest.get('christmas_slots')
    if 'christmas_slots' in manifest:
        if not isinstance(christmas,list) or len(christmas)>4 or any(not isinstance(k,str) or not re.fullmatch(r'christmas_[a-z0-9_]{1,29}',k) for k in christmas) or len(set(christmas))!=len(christmas):
            raise ValueError('Invalid Christmas slots')
        if manifest.get('tile_size')!=[984,930] or manifest.get('light_color_mode') not in ('rgb','baked'):
            raise ValueError('Invalid extended scene manifest')
        # Validate PNG IHDR geometry for the extended contract, without decoding
        # untrusted image data in the installer.
        import struct
        for season in seasons:
            b=assets[f'relight-v3/{season}-christmas.png']
            if len(b)<24 or b[12:16]!=b'IHDR' or struct.unpack('>II',b[16:24])!=(984*max(3,len(christmas)),930):
                raise ValueError('Invalid Christmas atlas dimensions')
    slots = manifest.get('light_slots')
    if not isinstance(slots, list) or not 1 <= len(slots) <= 14 or any(not isinstance(s,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', s) for s in slots) or len(set(slots)) != len(slots):
        raise ValueError('Invalid light slots')
    for n, b in assets.items():
        if n.endswith('.png') and not b.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Invalid PNG')
        if n.endswith('.webp') and not (b[:4] == b'RIFF' and b[8:12] == b'WEBP'):
            raise ValueError('Invalid WebP')
    starter = data[next(iter(starters))].decode('utf-8') if starters else ''
    if len(starter) > 32768:
        raise ValueError('Starter configuration too large')
    return scene, assets, starter

def install_scene(root, path, digest):
    scene, assets, starter = validate(path, digest)
    with locked(root):
        dest = root / scene
        no_symlink(dest)
        if dest.exists():
            if not dest.is_dir():
                raise ValueError('Scene path is not a directory')
            existing = set()
            for item in dest.rglob('*'):
                no_symlink(item)
                if item.is_file():
                    existing.add(item.relative_to(dest).as_posix())
            if existing != set(assets) or any((dest / k).read_bytes() != v for k,v in assets.items()):
                raise ValueError('Scene version exists with different content')
        else:
            stage = Path(tempfile.mkdtemp(dir=root, prefix='.scene-'))
            try:
                for k,v in assets.items():
                    target = stage / k
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(v)
                    target.chmod(0o644)
                stage.chmod(0o755)
                os.rename(stage, dest)
            finally:
                if stage.exists():
                    shutil.rmtree(stage)
    return {'scene_base': '/local/fox-home/house/' + scene, 'starter': starter}

