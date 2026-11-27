# Imperial colours and wordmark

Checked on 26 November 2026 for the local student project.

## Screen colours

| Colour | RGB | Hex | Suggested role |
| --- | --- | --- | --- |
| Imperial Blue | 0, 0, 205 | `#0000CD` | Wordmark and primary action |
| Imperial Dark Blue | 0, 0, 128 | `#000080` | Darker interactive state |
| Imperial Light Grey | 245, 245, 245 | `#F5F5F5` | Neutral surface |

These values come from the university’s official presentation theme. White text against Imperial Blue has a calculated contrast ratio of 11.16 to 1. Check text, focus rings and control boundaries separately whenever their actual backgrounds differ. [Imperial’s RGB definitions](https://github.com/ImperialCollegeLondon/imperial_latex_templates/blob/67242957a460ae7cbc41c8917272660109e615d8/beamercolorthemeImperial.sty#L11-L14)

## Artwork

The university’s current wordmark reads **Imperial**. Its full name is **Imperial College London**. Use `frontend/public/imperial-logo.svg` on white, size it proportionally and provide an accessible name identifying the university. Keep the student project title and prototype status in ordinary interface text. [Imperial’s brand announcement](https://www.imperial.ac.uk/media/imperial-college/administration-and-support-services/secretariat/public/information-governance/Imperial-Brand-Project-FOI.pdf)

The SVG is a vector export of `Images/ICL_Logo_Blue_RGB.pdf`, the university’s digital master in its academic template repository. Poppler’s `pdftocairo -svg` converted the outlined letters with their original aspect ratio of 1548 to 170 and RGB blue. The source PDF’s SHA-256 is `2069722ae94bc36598e18680bedf8c554a0f5aa120196a7827a6ad873ab6f669`. An Imperial account also gives access to the Brand Hub’s master downloads. [Original RGB artwork](https://github.com/ImperialCollegeLondon/imperial_latex_templates/blob/67242957a460ae7cbc41c8917272660109e615d8/Images/ICL_Logo_Blue_RGB.pdf) · [Imperial Brand Hub](https://brand.imperial.ac.uk/)

## Use by the project team

© Imperial College London, 2024. The template licence limits the use of its logo and fonts to Imperial staff and students conducting university business. Regulation 7.1.5 permits routine use of the name and logo for academic work of university departments. The local prototype assumes this group is completing Imperial departmental coursework. The brand asset stays subject to Imperial’s own terms if the team licenses its application code. [Asset licence](https://github.com/ImperialCollegeLondon/imperial_latex_templates/blob/67242957a460ae7cbc41c8917272660109e615d8/LICENSE) · [Imperial regulation 7.1](https://www.imperial.ac.uk/media/imperial-college/administration-and-support-services/secretariat/new-library-may-24/Regulations-%28updated-Mar-2025%29.pdf)

Before extending the audience to a public policy-advice service, agree the intended public branding with the supervising department or Imperial’s Brand and Creative team. An independent project can identify Imperial College London in the source links and display its own project name in the header. [Brand and Creative contacts](https://www.imperial.ac.uk/communications/teams-people/brand-and-creative/)
