"""Export the existing illustrative markings for the offline Blender scene."""
import json
from pathlib import Path
import radar_3d

if __name__ == '__main__':
    original = json.loads(radar_3d.ASSET.read_text())['vertices']
    center = [(min(p[i] for p in original)+max(p[i] for p in original))/2 for i in range(3)]
    vertices, faces, radius, materials = radar_3d.mesh('a320')
    markings = [[tuple(p[i]+center[i] for i in range(3)) for p in [vertices[j] for j in face]]
                for face, mat in zip(faces, materials) if mat is not None]
    path = Path(__file__).parent/'render-review/markings.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(markings))
    print(f'{len(markings)} marking triangles: {path}')
