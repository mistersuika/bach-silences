# Notice: third-party data

The chorale encodings in `src/bach_silences/chorales/` are not part of this project's own work. They come from:

**Bach Chorales Figured Bass dataset (BCFB), version 2.0**
by Yaolong Ju, Sylvain Margot, Cory McKay, Luke Dahn and Ichiro Fujinaga.
Source: https://github.com/juyaolongpaul/Bach_chorale_FB (folder `FB_source/translated_kern`, commit `431c5c0`).
Licence: Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/

Related publication: Ju, Y., Margot, S., McKay, C., Dahn, L. and Fujinaga, I. (2020). Automatic Figured Bass Annotation Using the New Bach Chorales Figured Bass Dataset. Proceedings of the 21st International Society for Music Information Retrieval Conference.

The dataset encodes chorales by Johann Sebastian Bach (1685-1750) after the Neue Bach-Ausgabe. The music itself is in the public domain.

## What is included and what was changed

- 104 of the 143 `**kern` files are included: those that contain exactly one continuo line with its figures and four voices. The others, which have extra instrumental parts, were left out.
- The included files are copied byte for byte. Nothing in them was modified.
- When reading them, this project ignores the continuo line and the figured bass, and uses only the four voices.

## Images

The images in `docs/`, and any image rendered from the bundled files, are adaptations of the dataset: they are derived from its encodings of the four voices. They are shared under the same attribution: Bach Chorales Figured Bass dataset (BCFB) v2.0, CC BY 4.0, with the changes described above.
