# Voices made from local speakers

Pokka comes with one or two voices a language. The ones here were made from openly
licensed recordings of people from the place, a few sentences each. A voice file holds
how someone sounds, not their recording.

| Voice | Speaker | From | Licence |
|---|---|---|---|
| `bn-BD` Bangladesh | `ban_00779` | [Bengali](https://www.openslr.org/37/), SLR37 | CC BY-SA 4.0 |
| `en-IN` India | `p248` | [CSTR VCTK Corpus](https://datashare.ed.ac.uk/handle/10283/3443), in the version cleaned by [Kyutai](https://huggingface.co/kyutai/tts-voices) | CC BY 4.0 |
| `en-NG` Nigeria | `ngf_12484` | [Nigerian English](https://www.openslr.org/70/), SLR70 | CC BY-SA 4.0 |
| `en-ZA` South Africa | `p323` | CSTR VCTK Corpus, as above | CC BY 4.0 |
| `es-AR` Argentina | `arf_05223` | [Argentinian Spanish](https://www.openslr.org/61/), SLR61 | CC BY-SA 4.0 |
| `es-CL` Chile | `clf_08784` | [Chilean Spanish](https://www.openslr.org/71/), SLR71 | CC BY-SA 4.0 |
| `es-CO` Colombia | `cof_03034` | [Colombian Spanish](https://www.openslr.org/72/), SLR72 | CC BY-SA 4.0 |
| `es-PE` Peru | `pef_03034` | [Peruvian Spanish](https://www.openslr.org/73/), SLR73 | CC BY-SA 4.0 |
| `es-PR` Puerto Rico | `prf_05223` | [Puerto Rican Spanish](https://www.openslr.org/74/), SLR74 | CC BY-SA 4.0 |
| `es-VE` Venezuela | `vef_05223` | [Venezuelan Spanish](https://www.openslr.org/75/), SLR75 | CC BY-SA 4.0 |

The SLR sets are Google's, described in Sodimana et al. (SLTU 2018) and Guevara-Rukoz et
al. (LREC 2020). Each voice file is shared under the licence of its recording. The rest
of this repository keeps its own licence.

## Making another

Use about 10 seconds of clear speech from someone who agreed to this use:

```python
import numpy as np
from pokka import PokkaTTS

tts = PokkaTTS.from_pretrained("bgub/pokka", variant="pokka", backend="cpu")
np.save("bn-BD.npy", tts.encode_voice("clip.wav"))
```
