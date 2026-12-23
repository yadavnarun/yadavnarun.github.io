"""Why is my Blender script slow? Build N small spheres three ways and time them.

    blender -b --factory-startup -P icospheres.py -- 200 400 800

1. one bmesh, one create_icosphere call per sphere (the obvious way)
2. a fresh bmesh per sphere, arrays joined at the end
3. one sphere, copied N times with numpy

The script also checks that all three give the same vertices, bit for bit.
From https://narun.in/notes/blender-python-slow-bmesh (MIT licence)
"""
import random
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix


def places(n):
    r = random.Random(5)
    return [Matrix.Translation([r.random() * 50 for _ in range(3)]) @ Matrix.Scale(.2 + r.random(), 4)
            for _ in range(n)]


def sphere(bm, matrix=Matrix()):
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=matrix)


def to_arrays(bm):
    mesh = bpy.data.meshes.new("tmp")
    bm.to_mesh(mesh)
    bm.free()
    points = np.empty(len(mesh.vertices) * 3, "f")
    mesh.vertices.foreach_get("co", points)
    corners = np.empty(len(mesh.loops), "i")
    mesh.loops.foreach_get("vertex_index", corners)
    bpy.data.meshes.remove(mesh)
    return points.reshape(-1, 3), corners


def one_bmesh(spots):
    bm = bmesh.new()
    for m in spots:
        sphere(bm, m)
    return to_arrays(bm)


def bmesh_each(spots):
    points, corners, offset = [], [], 0
    for m in spots:
        bm = bmesh.new()
        sphere(bm, m)
        p, c = to_arrays(bm)
        points.append(p)
        corners.append(c + offset)
        offset += len(p)
    return np.concatenate(points), np.concatenate(corners)


def copies(spots):
    bm = bmesh.new()
    sphere(bm)
    p, c = to_arrays(bm)
    m = np.array(spots, "f")
    points = np.einsum("nij,vj->nvi", m[:, :3, :3], p) + m[:, None, :3, 3]
    corners = c + np.arange(len(m), dtype="i")[:, None] * len(p)
    return points.reshape(-1, 3), corners.ravel()


def to_mesh(points, corners):
    """Triangles only. Building the final mesh from arrays is one call per array."""
    mesh = bpy.data.meshes.new("spheres")
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.ravel())
    mesh.loops.add(len(corners))
    mesh.loops.foreach_set("vertex_index", corners)
    mesh.polygons.add(len(corners) // 3)
    mesh.polygons.foreach_set("loop_start", np.arange(0, len(corners), 3, dtype="i"))
    mesh.update()
    return mesh


print(f"Blender {bpy.app.version_string}")
print(f"{'spheres':>8} {'one bmesh':>12} {'bmesh each':>12} {'numpy copies':>13}   same vertices")
for n in [int(x) for x in sys.argv[sys.argv.index("--") + 1:]] or [200, 400, 800]:
    spots, seconds, out = places(n), [], []
    for build in (one_bmesh, bmesh_each, copies):
        start = time.perf_counter()
        out.append(build(spots))
        to_mesh(*out[-1])
        seconds.append(time.perf_counter() - start)
    same = all(np.array_equal(a, b) for other in out[1:] for a, b in zip(out[0], other))
    print(f"{n:8} {seconds[0]:10.2f} s {seconds[1]:10.2f} s {seconds[2]:11.3f} s   {same}", flush=True)
