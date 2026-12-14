from pathlib import Path
import hashlib,zipfile,sys
root=Path("kit")
files={p.relative_to(root).as_posix():p.read_bytes() for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
files['SHA256SUMS']=''.join(hashlib.sha256(b).hexdigest()+'  '+k+'\n' for k,b in files.items()).encode()
with zipfile.ZipFile(sys.argv[1],'w') as z:
 for path,data in files.items():
  z.writestr(zipfile.ZipInfo(path,(2026,12,14,0,0,0)),data,compress_type=8)
