---
name: Your scan's DPI after the AI shrinks it
kind: Method
short: Most AI APIs shrink a page before the model reads it. How many DPI survive on A4 and Letter, how tall small print ends up, and when cutting the page helps.
metaTitle: What DPI to Scan Invoices for AI (Claude, GPT, Gemini)
metaDesc: AI APIs shrink your scan first. DPI left on A4 and Letter under each documented rule, pixel height of 6, 8 and 10 pt text, and when to cut the page.
h1: Why AI misreads the small print on scanned invoices, and what scan DPI can fix
published: 2026-12-26
updated: 2026-12-26
order: 84
group: Engineering
services: llm-application-development, ai-automation
related: extraction-accuracy-fresh-samples, agent-tool-returns-image-base64-text-or-omitted-by-framework, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-invoice-extraction-1-250-becomes-1-25-decimal-comma
---

One cause you can check is that the AI API shrinks your page before the model sees it. Send a whole A4 scan to a Claude model older than 4.7 and about 112 DPI is left, whether you scanned at 150, 300 or 600. Some older OpenAI models get about 93. Scanning higher can't fix that. Scan at 300 DPI, pick the most detailed image setting, and cut the page into overlapping parts when the small print matters.

## What's left of an A4 page

I took the resize rules from the official docs on 25 December 2026, coded them, and ran page sizes through them.

^ A whole A4 page sent as one image: DPI that reaches the model. Calculated from the documented rules, no API was called.
| Documented rule | Scan at 150 | Scan at 200 | Scan at 300 | Scan at 600 |
|---|---|---|---|---|
| Anthropic: models before Claude 4.7 | 112 | 112 | 112 | 112 |
| Anthropic: Claude 4.7 and later | 150 | 196 | 196 | 196 |
| OpenAI: gpt-4.1, gpt-4o, gpt-4o-mini, gpt-5.1 at `high` or `auto` | 93 | 93 | 93 | 93 |
| OpenAI: gpt-4.1-mini, gpt-5.2 at any detail; gpt-5.4 family at `low` | 150 | 175 | 175 | 175 |
| OpenAI: gpt-5.4 family at `high` or `auto`; gpt-5.5, gpt-5.6 family, gpt-6-astra at `high` | 150 | 161 | 161 | 161 |
| OpenAI: gpt-5.4 family at `original`; gpt-5.5 at `original` or `auto` | 150 | 200 | 300 | 323 |
| OpenAI: gpt-5.5, gpt-5.6 family, gpt-6-astra at `low` | 44 | 44 | 44 | 44 |
| OpenAI: gpt-5.6 family, gpt-6-astra at `original` or `auto` | 150 | 200 | 300 | rejected |

**OpenAI's newest models have no row** because its sizing table doesn't list them. That's gpt-6.3-astra, gpt-6.2-sol, gpt-6.1-terra and gpt-6-luna, checked on 26 December. [One research team](https://arxiv.org/html/2611.22709) measured GPT-6 Luna and GPT-6.1 Sol: full size at `auto`, an error above 30,000 patches, and at most 2,500 patches at `high`. That's what the gpt-6-astra rows do. The 93 DPI row is on its way out too. OpenAI [shuts down](https://developers.openai.com/api/docs/deprecations) gpt-4o, gpt-4o-mini and gpt-4.1 on 14 January 2027, and gpt-5.1 on 1 April.

The last cell of the table is the odd one. A 600 DPI A4 scan needs 34,320 patches of 32 pixels, and OpenAI [rejects anything over 30,000](https://developers.openai.com/api/docs/guides/images-vision) instead of shrinking it. The limit sits at about 561 DPI for A4 and 572 for Letter. So the "better" scan gets you an error.

Anthropic has [two limits](https://platform.claude.com/docs/en/build-with-claude/vision), the long edge and a count of 28-pixel patches. On a page the patch count bites first, so scaling to "1,568 pixels on the long side" by hand gives you the wrong size.

Your own tool can shrink the page before the API does. In [a paperless-gpt report](https://github.com/icereed/paperless-gpt/issues/792), invoices a person could read came back as "unreadable scan" with gpt-4o-mini. The reporter says a direct GPT vision call read the same PDF fine, and suspects the tool's own PDF-to-image step. The issue is still open, so that's a suspicion. Check the size of the image you actually send.

**Google isn't in the table** because its docs give no pixel size. For Gemini 3 and 4 they give [a token budget per image](https://ai.google.dev/gemini-api/docs/media-resolution): 280, 560, 1,120 (the default) or 2,240. One research team [estimated](https://arxiv.org/html/2611.22709) from reading tests that Gemini 3.8 Flash keeps a long side of about 2,300 to 2,600 pixels at `high`. On A4 that would be 197 to 222 DPI. It's an estimate for one model, made on landscape images, and the authors say it may be too high. Google's image page also still describes 768-pixel tiles, but its [Cloud docs](https://docs.cloud.google.com/gemini/platform/models/capabilities/image-understanding) say Gemini 3 replaced the older tiling method.

## Where a higher scan DPI stops helping

Up to the number below, more scan DPI gives the model more pixels. Above it, you get the same pixels and a bigger file. "2 parts" is top and bottom halves, "4 parts" is two by two. Neighbours share a strip a tenth of the page wide.

^ Scan DPI above which the model gets no more pixels, for the whole page / 2 parts / 4 parts
| Documented rule | A4 | US Letter |
|---|---|---|
| Anthropic: models before Claude 4.7 | 112 / 149 / 203 | 112 / 153 / 204 |
| Anthropic: Claude 4.7 and later | 196 / 264 / 357 | 199 / 269 / 361 |
| OpenAI: gpt-4.1, gpt-4o, gpt-4o-mini, gpt-5.1 at `high` or `auto` | 93 / 120 / 169 | 90 / 127 / 164 |
| OpenAI: gpt-4.1-mini, gpt-5.2 at any detail; gpt-5.4 family at `low` | 175 / 248 / 318 | 186 / 241 / 339 |
| OpenAI: gpt-5.4 family at `high` or `auto`; gpt-5.5, gpt-5.6 family, gpt-6-astra at `high` | 161 / 217 / 294 | 162 / 222 / 296 |
| OpenAI: gpt-5.4 family at `original`; gpt-5.5 at `original` or `auto` | 325 / 437 / 591 | 328 / 444 / 597 |
| OpenAI: gpt-5.5, gpt-5.6 family, gpt-6-astra at `low` | 44 / 62 / 80 | 47 / 60 / 85 |
| OpenAI: gpt-5.6 family, gpt-6-astra at `original` or `auto` | no ceiling, rejected above 561 / 758 / 1,020 | no ceiling, rejected above 572 / 771 / 1,040 |

Two halves help less than you'd hope, because half a page is still as wide as the page. Four parts give about 1.8 times the DPI under the strictest rules.

## How tall the small print ends up

Point size measures the box a font is drawn in, and the letters are shorter than that. So I list what you actually read: the **capital height** (digits are about the same) and the **x-height**, the height of a small "x". The ratios come from the Arial font file: 0.716 and 0.519 of the point size.

^ Pixels tall after resizing, A4 scanned at 300 DPI, Arial. Capital height / x-height.
| Documented rule | 6 pt, whole | 6 pt, 4 parts | 8 pt, whole | 8 pt, 4 parts | 10 pt, whole | 10 pt, 4 parts |
|---|---|---|---|---|---|---|
| Anthropic: models before Claude 4.7 | 6.7 / 4.8 | 12.1 / 8.8 | 8.9 / 6.4 | 16.2 / 11.7 | 11.1 / 8.1 | 20.2 / 14.6 |
| Anthropic: Claude 4.7 and later | 11.7 / 8.5 | 17.9 / 13.0 | 15.6 / 11.3 | 23.9 / 17.3 | 19.5 / 14.1 | 29.8 / 21.6 |
| OpenAI: gpt-4.1, gpt-4o, gpt-4o-mini, gpt-5.1 at `high` or `auto` | 5.5 / 4.0 | 10.1 / 7.3 | 7.4 / 5.4 | 13.4 / 9.7 | 9.2 / 6.7 | 16.8 / 12.2 |
| OpenAI: gpt-4.1-mini, gpt-5.2 at any detail; gpt-5.4 family at `low` | 10.5 / 7.6 | 17.9 / 13.0 | 13.9 / 10.1 | 23.9 / 17.3 | 17.4 / 12.6 | 29.8 / 21.6 |
| OpenAI: gpt-5.4 family at `high` or `auto`; gpt-5.5, gpt-5.6 family, gpt-6-astra at `high` | 9.6 / 7.0 | 17.5 / 12.7 | 12.9 / 9.3 | 23.4 / 16.9 | 16.1 / 11.6 | 29.2 / 21.1 |
| OpenAI: gpt-5.4 family at `original`; gpt-5.5 at `original` or `auto` | 17.9 / 13.0 | 17.9 / 13.0 | 23.9 / 17.3 | 23.9 / 17.3 | 29.8 / 21.6 | 29.8 / 21.6 |
| OpenAI: gpt-5.5, gpt-5.6 family, gpt-6-astra at `low` | 2.6 / 1.9 | 4.8 / 3.4 | 3.5 / 2.5 | 6.3 / 4.6 | 4.4 / 3.2 | 7.9 / 5.7 |
| OpenAI: gpt-5.6 family, gpt-6-astra at `original` or `auto` | 17.9 / 13.0 | 17.9 / 13.0 | 23.9 / 17.3 | 23.9 / 17.3 | 29.8 / 21.6 | 29.8 / 21.6 |

Letter comes out within about a pixel. The files for [A4](/notes/small-print-dpi-a4.csv) and [Letter](/notes/small-print-dpi-letter.csv) have every mix of scan DPI, parts and size. For another font or DPI: points ÷ 72 × DPI left × the font's ratio. Courier New capitals are only 0.571, so 6 point Courier at 112 DPI is about 5 pixels.

## How small is too small?

Two studies measured it.

**A clean label.** [A November 2026 paper](https://arxiv.org/html/2611.22709) printed random five-character codes in black on a white label and asked seven models to read them. It left out look-alikes such as O and 0, so real invoice codes are harder. It measures text by capital height in pixels, so it fits my table. On the smallest canvas, 1024 by 768, the size each model got right half the time was 6 pixels or less.

**A full page.** [FICO](https://aclanthology.org/2026.findings-acl.1758.pdf), a 2026 benchmark, drew A4 pages packed with text in Noto Sans and counted wrong characters. The capital heights are my maths:

^ Character error rate on packed A4 pages, from FICO table 3. GPT-5.2 at high detail, Gemini at medium resolution
| Page | Capitals, about | GPT-5.2 | Gemini 3 Flash |
|---|---|---|---|
| 11 pt at 96 DPI | 10.5 px | 6.5% | 2.3% |
| 7 pt at 96 DPI | 6.7 px | 37.9% | 9.2% |
| 11 pt at 56 DPI | 6.1 px | 36.4% | 2.1% |

So 6 to 7 pixels is a risky place for a digit you're going to pay. 6 point text lands there or lower on the strictest rules. 8 point lands at 7 to 9. Pixel height isn't the whole story though: Gemini 3 Flash did fine at 6.1 pixels and much worse at 6.7, where the page held more text. Neither study used scanned invoices, and an invoice has less text than those pages, so don't read these as your error rate. If your small print arrives at 15 pixels and still comes back wrong, resizing probably isn't your problem.

## What it looks like

I made up an invoice, softened it, added noise and JPEG compression to fake a scan, then resized it to the sizes above. [Here are the crops](/notes/small-print-dpi-crops.png). What I saw:

- **93 DPI, 6 point:** in the made-up code `8365-3B8S-0O6`, the 3, B, 8 and S turn into similar grey blobs. I can read it because I know what it says.
- **112 DPI, from 300 and 600 scans:** close to identical to my eye.
- **112 DPI, from a 150 scan:** greyer and softer than from 300. The pixel count is the same, but my fake scanner's blur covers more of each letter at 150. So the ceiling counts pixels, and it's no reason to scan right at it.
- **Four parts, 203 DPI:** close to the untouched scan.

That's me looking at one fake page. No model read it, and the APIs may shrink with a different filter than I did.

## Sending the PDF is a different path

^ What the docs say happens to a PDF page, read 25 December 2026
| Provider | What the docs say | What I couldn't find |
|---|---|---|
| Anthropic | Each page becomes an image, plus its extracted text. The page image uses [at most 1,568 visual tokens on every model](https://platform.claude.com/docs/en/build-with-claude/pdf-support) | The DPI it's drawn at |
| Google | Pages are drawn as ["2-megapixel images (288 DPI)"](https://ai.google.dev/gemini-api/docs/document-processing). Default budget is 560 tokens a page, half the image default. Gemini Helium gets only the page image unless you ask for the text too | Which of those two numbers holds |
| OpenAI | Page images plus extracted text. [`detail`](https://developers.openai.com/api/docs/guides/file-inputs) defaults to `high` from GPT-5.6 and `low` before. Chat Completions doesn't support it for files | The size of the page image |

The Anthropic row matters most. A newer Claude model keeps about 196 DPI when you send an A4 page as an image. Send the same page inside a PDF and the older limit applies, so 112 at most by my maths.

Google's two numbers can't both be true for A4. Two megapixels is about 144 DPI, and 288 DPI would be 8 megapixels. Google also says quality "typically saturates at `medium`" for PDFs, so test before paying for `high`.

A PDF made on a computer carries real text, and that text can save you. I found nothing on these pages about what gets extracted from a pure scan with no text layer. I'd assume nothing.

## What else helps, where someone measured it

- **Cutting up the image.** In the November paper, sending an overview plus up to nine tiles added 11 to 14.5 points for the Claude and Gemini models on 601 questions about small details in photos. It helped even when Claude hadn't shrunk the photo. Photos, though, not invoices.
- **Zooming in two steps.** Ask which region holds the answer, then send that region cut from the original. On those photos it came within 2.5 points of tiles or beat them, with about 40% of the image tokens.
- **Enlarging a poor scan.** In FICO, stretching the 56 DPI pages back to 96 DPI size, with no new detail, took GPT-5.2 from 36.4% wrong characters to 7.1%. Gemini 3 Flash barely moved (2.1% to 1.7%).
- **Skipping black-and-white mode and heavy JPEG.** Same benchmark, 96 DPI pages: GPT-5.2 went from 6.5% to 7.6% with pure black and white, and to 9.8% with JPEG at quality 10. Gemini 3 Flash didn't get worse.
- **Asking two models.** OpenRouter [flagged the words where two models disagreed](https://openrouter.ai/blog/insights/best-ocr-model/). Its best pair caught 34 of 35 wrong ones, with 10 false alarms, on eight pages it made itself. It's a vendor's own blog, and a small test.

## What I'd do

1. Scan at 300 DPI in greyscale. In four parts, 6 point capitals then arrive at about 10 to 18 pixels under every rule except `low`. A 600 DPI page can get you rejected.
2. If the PDF has a real text layer, use it.
3. If it's a pure scan, turn pages into images yourself so you control the size.
4. Set the detail level on purpose. On the gpt-5.4 family, `auto` means `high`, and only `original` keeps a 300 DPI page whole.
5. If capitals land under about 10 pixels, send the whole page plus two or four parts. 10 is my own margin above the numbers here, so test it. The whole page keeps the context, and the overlap saves rows that sit on a cut. Remove lines that show up twice.
6. On Claude, add [`"transformations": {"oversized_image": "error"}`](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates) to the image block. Then a shrink fails loudly and tells you the size that fits.
7. Score it on [documents you haven't tuned on](/notes/extraction-accuracy-fresh-samples).

Watch one more limit: with over 20 images in a request, Anthropic applies a stricter size cap and suggests staying under 3,000 pixels a side. A 300 DPI A4 page is 3,508 tall.

## The calculator

[small-print-dpi.py](/notes/small-print-dpi.py) is one file with no dependencies, and it sends nothing anywhere.

```bash your page, your font size
python small-print-dpi.py --page letter --points 6 8
python small-print-dpi.py --page 4x9 --dpi 300
python small-print-dpi.py --check
```

`--check` runs 15 worked examples from the docs. I also ran it against Anthropic's reference code on 40,000 random sizes for both limits, with no mismatch. One oddity: Anthropic's table says a 2000x1500 image becomes 1269x952, and their own code returns 1270x952. I followed the code. OpenAI gives no worked size for its 768, 2,048 and 6,000 pixel rules, so those rest on my reading of the text.

## Limits

- This is maths on documented rules. I didn't call any model, and rules change without your code changing.
- I only calculated models in OpenAI's sizing table. Older ones like gpt-5 and o3 aren't in it, and neither are its newest.
- Handwriting, faded thermal paper and skew are separate problems.

## Quick answers

### Is 300 DPI enough to scan invoices for AI?

For a whole page, yes under these rules, except OpenAI's `original` setting. That can use about 325 DPI on gpt-5.4 and gpt-5.5, and up to about 561 on the gpt-5.6 family and gpt-6-astra before the page is rejected. The bigger question is what's left after resizing: from 44 to 300 DPI for the same 300 DPI A4 scan, depending on model and setting.

### Should I send a scanned invoice as a PDF or as an image?

For small print on a pure scan, I'd send images, because you control the size. On newer Claude models the docs give PDF pages the smaller, older limit. For PDFs with real text inside, the PDF route can also pass that text along. Gemini Helium only does it if you ask.

### Does cropping help if the scan is low resolution?

It stops further shrinking and can't bring back lost detail. Enlarging the crop may still help: in one benchmark it cut GPT-5.2's errors a lot and did little for Gemini 3 Flash.

## Sources

- [Anthropic: vision, resolution and token cost](https://platform.claude.com/docs/en/build-with-claude/vision)
- [Anthropic: how Claude resizes and pads images](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates)
- [Anthropic: PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support)
- [Google: media resolution](https://ai.google.dev/gemini-api/docs/media-resolution)
- [Google Cloud: image understanding](https://docs.cloud.google.com/gemini/platform/models/capabilities/image-understanding)
- [Google: document understanding](https://ai.google.dev/gemini-api/docs/document-processing)
- [OpenAI: images and vision](https://developers.openai.com/api/docs/guides/images-vision)
- [OpenAI: file inputs](https://developers.openai.com/api/docs/guides/file-inputs)
- [OpenAI: deprecations](https://developers.openai.com/api/docs/deprecations)
- [Vohra and Xu, Know When to Zoom, November 2026](https://arxiv.org/abs/2611.22709)
- [Tu et al., FICO, Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.1758.pdf)
- [OpenRouter: OCR models measured on eight made-up scans, 2026](https://openrouter.ai/blog/insights/best-ocr-model/)
