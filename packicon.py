from pathlib import Path
import struct
types={16:('icp4','ic11'),32:('icp5','ic12'),128:('ic07','ic13'),256:('ic08','ic14'),512:('ic09','ic10')}
def chunk(k,data):return struct.pack('>4sI',k.encode('ascii'),len(data)+8)+data
payload=b''
for n,ids in types.items():
 for key,scale in zip(ids,('','@2x')):
  image=Path(f'AppIcon.iconset/icon_{n}x{n}{scale}.png').read_bytes()
  size=n*(2 if scale else 1)
  assert image.startswith(b'\x89PNG') and struct.unpack('>II',image[16:24])==(size,size)
  payload+=chunk(key,image)
Path('AppIcon.icns').write_bytes(chunk('icns',payload))
