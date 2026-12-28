# How to photograph a climbing hold

Good photos matter more than any setting. Allow a few minutes per hold. An iPhone is good enough;
no special equipment is needed.

Based on [Apple's capture guidelines](https://developer.apple.com/documentation/realitykit/capturing-photographs-for-realitykit-object-capture)
and our own scans.

## Before you start

- **Scan one size per shape.** If the same shape exists in several sizes, scan one and scale it later.
- **Clean the hold.** Brush off the chalk: it ends up in the texture and changes the measured colour.
- **Measure it.** Write down length, width and height in centimetres. You need them in Blender,
  because the size of the generated model cannot be trusted.
- **Take one reference photo with a tape measure** next to the hold. Keep it out of the photo folder
  used for generation.

## Set up

- **Lay the hold on its back**, on a flat surface it stands out from. Walk around it.
- **Use soft, even light**: an overcast day, or a bright room with several lights.
  Avoid flash, direct sun and hard shadows.
- **Leave space to walk all the way around.**
- **Add detail for plain holds.** Smooth, single-colour holds are the hardest, because the software
  has nothing to recognise from one photo to the next. A patterned surface underneath, such as a
  newspaper, may help. So can a few pieces of tape on the hold, but you will have to paint over them in Blender.
- **Avoid shine.** Glossy dual-texture parts reflect the room. Turn or soften the lights.

## iPhone settings

- Main **1x** camera, normal photo mode. No Portrait, no Live Photo, no zoom, no flash.
- **Lock focus and exposure**: long-press on the hold until "AE/AF Lock" appears.
- Keep the format on HEIC (High Efficiency). JPG works too.
- **LiDAR** (iPhone Pro) is welcome but not required. Photos that contain depth data let Apple's
  software estimate the real size. Photos from the normal Camera app may not contain it,
  so measure the hold anyway.

## Take the photos

Take **30 to 60 photos** in three circles around the hold:

| Circle | Camera position | Photos |
|---|---|---|
| Low | Almost level with the surface | 10 to 20 |
| Middle | About 45° above | 10 to 20 |
| High | Looking steeply down | 10 to 20 |

Finish with one or two photos from straight above.

- **Overlap:** neighbouring photos should share at least 70% of what they show. Below 50%,
  generation may fail. In practice: one small step, one photo.
- **Fill the frame** with the hold, without cutting any part off.
- **Stand still** for each photo. One blurry photo is worse than a missing one.
- **Don't move the hold**, and don't change the light or zoom.
- For deep pockets and undercuts, add a few photos that look into them.

## Transfer

AirDrop the photos to your Mac and put them in **one folder per hold**. Delete blurry photos and
anything that isn't this hold.

Photos contain your GPS position. In the AirDrop share sheet, tap *Options* and turn off *Location*.

## If generation fails

| Message or problem | What to try |
|---|---|
| Many photos "skipped" | Smaller steps between photos; more background detail |
| All attempts fail | Retake with softer light, and tape or a patterned surface for plain holds |
| Holes in the model | Add photos of that area from closer and lower |
| Melted or wavy surface | Reduce reflections, lock focus, remove blurry photos |
| Floor attached to the hold | Normal. Cut it off in Blender |
