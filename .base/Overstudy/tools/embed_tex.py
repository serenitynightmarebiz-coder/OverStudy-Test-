#!/usr/bin/env python3
"""Embed an external PNG as a GLB material's baseColorTexture.

The Elegant Crow nature pack ships 101 textures but its FBX files bind none of
them - every material comes through with no image node - so a straight Blender
export produces grey, textureless foliage. The pack's naming is regular
(tree01_summer.png for tree01.fbx), so the map can be attached by name.

Usage: python3 tools/embed_tex.py <model.glb> <texture.png>
"""
import struct
import sys

import paint_glb as pg


def main():
    glb, tex = sys.argv[1], sys.argv[2]
    js, binc = pg.load_glb(glb)
    if js.get('materials', [{}])[0].get('pbrMetallicRoughness', {}).get('baseColorTexture'):
        print('already textured:', glb)
        return
    img = open(tex, 'rb').read()
    pad = b'\x00' * ((4 - len(binc) % 4) % 4)
    binc += pad
    js.setdefault('bufferViews', []).append(
        {'buffer': 0, 'byteOffset': len(binc), 'byteLength': len(img)})
    binc += img
    js.setdefault('images', []).append(
        {'bufferView': len(js['bufferViews']) - 1, 'mimeType': 'image/png',
         'name': tex.rsplit('/', 1)[-1]})
    js.setdefault('textures', []).append({'sampler': 0, 'source': len(js['images']) - 1})
    if 'samplers' not in js:
        js['samplers'] = [{'magFilter': 9728, 'minFilter': 9986, 'wrapS': 10497,
                           'wrapT': 10497}]
    for mat in js.get('materials', []):
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        # The pack's foliage is white-grey with no tint; the texture carries colour.
        pbr['baseColorFactor'] = [1, 1, 1, 1]
        pbr['baseColorTexture'] = {'index': len(js['textures']) - 1}
    js['buffers'] = [{'byteLength': len(binc) + ((4 - len(binc) % 4) % 4)}]
    pg.write_glb(glb, js, binc)
    print('textured', glb, 'with', tex.rsplit('/', 1)[-1])


if __name__ == '__main__':
    main()
