# Roadmap

## 1. Automate the Blender clean-up

A person confirms the result where a mistake would be easy to miss.

| Step | Plan |
|---|---|
| Remove parents, extra objects and loose pieces | Automatic |
| Reduce triangles | Automatic, towards a target count |
| Lay flat, cut the bottom | Detect the back plane, then ask for confirmation |
| Scale to real size | Automatic from the measured dimensions |
| Turn the top to -Y | Suggest, then ask for confirmation |
| Center and export | Automatic |

## 2. More engines

If one engine fails, try another. This also opens the tool to Linux and Windows.

### Adding an engine

1. Create `src/hold_digitizer/engines/<name>.py` with a subclass of `Engine`.
2. `check()` raises `DigitizerError` with a helpful message if the engine can't run here.
3. `generate()` writes only inside `output_dir` and returns a `RawModel`: an OBJ and its colour texture.
4. Register the class in `ENGINES` in `engines/__init__.py`.

Everything after that step works the same for every engine.

## 3. Later

- Publish finished holds to the dataset from the command line
- Test one-colour textures that the app can tint in any colour
- Use raw and cleaned pairs to train automatic clean-up
