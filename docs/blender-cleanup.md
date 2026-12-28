# Clean up a hold in Blender

This step is done by hand for now. Open the file that `generate` created:

```bash
open -a Blender holds/0000000031/hold.blend
```

The untouched scan stays in `work/`. Keep it: pairs of raw and cleaned holds could later train a
model that does this job.

## Checklist

1. **Remove parents.** Select the hold, `Alt+P` → *Clear and Keep Transformation*.
2. **Delete everything that isn't the hold** in the Outliner: empties, cameras, lights.
3. **Lay it flat.** Rotate the hold (`R`) until its back lies on the ground plane.
4. **Turn the top to -Y (important).** The side that points **up on the wall** must point to **-Y**.
   Rotate around Z only: `R`, then `Z`.
5. **Apply the rotation**: `Ctrl+A` → *Rotation*. Without this, Blender shows wrong dimensions.
6. **Cut the bottom.** Add a cube, place it over the floor and everything below the hold's back.
   On the hold, add a *Boolean* modifier, set to *Difference*, with the cube as object. If the cut
   fails or the cube stays attached, turn on *Hole Tolerant* under *Solver Options*. Apply the
   modifier, then delete the cube.
7. **Remove loose pieces.** In Edit Mode: `P` → *By Loose Parts*. Back in Object Mode, delete
   everything except the hold.
8. **Scale it to the real size (important).** Press `N` and compare *Dimensions* with your
   measurements. Scale all axes together (`S`), never only one. Then `Ctrl+A` → *Scale*.
9. **Reduce the triangles.** Add a *Decimate* modifier and lower *Ratio* until just before details
   disappear. Aim for 10,000 to 25,000 triangles. Apply it.
10. **Paint over marks**, if you put tape on the hold: use *Texture Paint* mode, then save the
    picture in the Image Editor with *Image → Save* (`Alt+S`). Saving the Blender file alone
    **loses the painting**.
11. **Center it.** *Object → Set Origin → Origin to Geometry*, then set location X and Y to 0.
    Move it along Z until the back is at **Z = 0**.
12. **Save** (`Ctrl+S`). Don't export: `finalize` does that.

Use a single material for the whole hold. `finalize` refuses holds with several textured materials.

```text
          Z  away from the wall
          │
          │   ┌──────┐
          │  /  hold  \
   -Y ◄───┴─/──────────\───  back of the hold at Z = 0
   up on the wall
```

## Then

```bash
hold-digitizer finalize 31
```

It prints the size for a last comparison with your measurements, and warns about too many triangles,
a remaining parent, or a wrong position or size. **It cannot check the -Y direction**, so look at
that yourself.
