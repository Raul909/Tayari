# The voices that read advice aloud

Some of the people a warning is for cannot read it. **Listen** reads the advice
in their language and, where we have one, in the accent of their country.

## Which voice you hear

1. **Tayari's own voice**, when there is a tested one for the language. It runs on
   our server ([`voice/`](../voice)) and is sent as short clips, about 200 KB a minute.
2. **Your device's voice** when that one is from your country and sounds natural,
   when you are offline or your browser is saving data, when our server is busy, and for languages
   we have no tested voice for.

If a language has neither, there is no Listen button. Advice in Somali read by an
English voice would be worse than none.

On the web, clips you have listened to stay on your device, so you can hear them again
offline.

## Tested voices

The model is [Pokka](https://huggingface.co/bgub/pokka), open source (Apache-2.0)
and light enough to run on an ordinary server without a graphics card.

Each voice read Tayari's [reviewed test advisories](language-accuracy/translations.md)
and one real advisory in its language, 26 to 40 lines. English was one advisory of seven.
A speech recogniser then wrote down what it heard, and we counted the letters that
differed. Zero is perfect. A few points are place names and spelling.

| Language | Accent | Letters misheard |
|---|---|---|
| Arabic | Modern Standard, as on the news | 1.9% |
| Bengali | Bangladesh, India | 1.3%, 1.9% * |
| Chinese | Mainland China | 4.3% |
| English | Britain, United States, Australia | 2.5%, 1.9%, 2.3% |
| English | India, Nigeria, South Africa | 2.5%, 2.5%, 2.3% |
| French | France | 0.9% |
| Hindi | India | 8.9% |
| Indonesian | Indonesia | 0.3% |
| Japanese | Japan | 2.1% |
| Persian | Iran | 3.8% |
| Portuguese | Brazil | 0.2% |
| Spanish | Latin America | 0.2% |
| Spanish | Argentina, Chile, Peru | 0.2%, 0.2%, 0.2% |
| Spanish | Colombia, Puerto Rico, Venezuela | 0.4%, 1.8%, 1.5% |
| Thai | Thailand | 2.1% * |
| Turkish | Türkiye | 0.7% |
| Urdu | Pakistan | 2.3% |
| Vietnamese | Vietnam | 2.3% |

Measured on 30 December 2026 with Pokka 1.1 and Whisper large-v3-turbo. That recogniser
is poor at Bengali and Thai: it scored our old and new voices about the same, at 20% and 10%.
So the two marked * are from Pokka 1.0, by a recogniser
[trained on Bangladeshi speech](https://huggingface.co/bengaliAI/tugstugi_bengaliai-asr_whisper-medium)
and by Whisper large-v3.

Filipino, Haitian Creole, Nepali, Pashto, Somali, Swahili and Tamil use the device's
voice: Pokka does not speak them. So does Portuguese outside Brazil, and Spanish in Spain.

Where a country has no voice of its own it gets the nearest: Uruguay hears the
Argentinian one, Bolivia the Peruvian, Ghana the Nigerian. The list is in
[`speech.py`](../backend/app/services/speech.py).

### No line is skipped

The model sometimes skips a sentence and gives back a tenth of a second of silence. It
did this to 5 of 26 Hindi lines, one of them the step about a family's emergency plan, and to no
other language. So every clip is now checked: if it is too short to hold its words, the line
is read again without its last full stop, which worked each time. If that failed too, your
device's voice would read the line.

### Bengali, in detail

Advice for Bangladesh used to be read by whatever Bengali voice a device listed
first. On a Mac that is an Indian one, and a robotic one. We compared the options on
20 sentences from our advisories. The accent score comes from a classifier trained on
recordings of Bangladeshi and Indian speakers: 1 is Bangladeshi, 0 is Indian.

| Voice | Letters misheard | Accent |
|---|---|---|
| Real Bangladeshi speakers | 1.7% | 0.63 |
| **Pokka, Bangladeshi speaker (used in Bangladesh)** | **1.3%** | **0.65** |
| Pokka, its own Bengali voice (used in India) | 1.9% | 0.10 |
| ZONOS3-Mini, its own voice | 1.8% | 0.29 |
| EMTIAZZ Bangladeshi VITS | 3.1% | 0.40 |
| Mac voice "Piya" (what was used before) | 10.3% | 0.11 |

The real speakers were reading different sentences. The classifier is a guide and not
a verdict: it placed 12 of 15 speakers it had never heard in the right country.
On 26 December 2026 we graded eight clips from the live app the same way, compressed as
people receive them: 0.4% misheard, accent 0.83.

### Numbers

Speech models misread digits: in our tests "03:40" in Arabic was heard as "43". So
numbers, times and units are written out as words before the voice sees them
([`voice/spoken.py`](../voice/spoken.py)).

## Help us get your language right

These tests show that the words are clear. We measured the accent only for Bengali; the
other voices come from recordings of people from those places. Only a person can say
whether a voice sounds like home, or like a machine. If yours sounds wrong, please
[tell us](https://github.com/Raul909/Tayari/issues): the language, the country, and what
was off.

## Limits

Our server speaks about as fast as you listen, one line at a time. It starts on the advice
when you open it and keeps what it has said for the next person. If you press Listen at once on
advice nobody has heard, it waits until the title and first sentence are ready, so there is no
silence between them. When many people listen to new advice at once, some hear their device's voice.

## Credits

- **Pokka** by bgub, Apache-2.0.
- **Bangladeshi Bengali**: made from a recording of one speaker in Google's
  [High quality TTS data for Bengali languages](https://www.openslr.org/37/)
  (Sodimana et al., SLTU 2018), CC BY-SA 4.0. Our voice file,
  [`voice/voices/bn-BD.npy`](../voice/voices), is shared under the same licence.
- **Spanish for Argentina, Chile, Colombia, Peru, Puerto Rico and Venezuela, and English for
  India, Nigeria and South Africa**: made from recordings of one speaker from each, in Google's
  open data sets and the CSTR VCTK Corpus. [Which speakers, and the licences](../voice/voices/README.md).
- **The other voices** come with Pokka, from openly licensed recordings:
  AI4Bharat Rasa (Bengali, India), CSTR VCTK (British and Australian English), Kyutai voice
  donations (American English), Google FLEURS-R (Arabic, Indonesian, Portuguese, Spanish,
  Thai, Turkish, Urdu, Vietnamese), SIWIS (French), IISc SYSPIN (Hindi), Lux Japanese Speech
  Corpus (Japanese), Mana-TTS (Persian) and AISHELL-3 (Chinese). Pokka's
  [attribution file](https://github.com/bgub/pokka/blob/main/docs/voice-attribution.md)
  has the full list and licences.
