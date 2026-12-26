`bn-BD.npy` is a Bangladeshi Bengali voice for the Pokka model, made from clip
`ban_00779_00976393107` of Google's
[High quality TTS data for Bengali languages](https://www.openslr.org/37/) (SLR37).

Like the recording, it is licensed
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The rest of this
repository keeps its own licence.

To make one from another recording of 6 to 9 seconds:

```python
import numpy as np
from pokka import PokkaTTS

tts = PokkaTTS.from_pretrained("bgub/pokka", variant="pokka", backend="cpu")
np.save("bn-BD.npy", tts.encode_voice("clip.wav", max_seconds=8.0))
```

Only use recordings whose speakers agreed to this use.
