You are doing an independent code + UI/motion review only. Do NOT implement, do not edit any files, do not commit, do not deploy, do not run wrangler, do not install packages, do not print secrets or env values, and do not read site/private/ (copyrighted transcripts, SRT, audio). Write the review to stdout and stop.

Repo: /workspace/language-learning-with-TV-shows
Branch: plan/ve-nha-di-con
Uncommitted work to review (plus new untracked files):
- site/index.html
- site/app.js
- site/styles.css
- site/lib/catalog.js
- site/lib/long-curriculum.js
- site/lib/motion.js
- tests/catalog.test.js
- tests/curriculum.test.js
- existing site/lib/curriculum.js (12-week short plan, should stay intact)
- existing tests (should still pass; npm test was 15/15)

Context (do not treat as already correct):
Alan asked to restructure the site into a language picker home. Vietnamese (Northern) keeps the existing 《回家吧，孩子》 course. Placeholder pages ("即将推出 / 剧集待选") for: English (US), French (Canada), Japanese (Tokyo standard), Spanish (US/Latin America), Cantonese (Hong Kong). Placeholders only, no content. Data/routes should make adding a language + show later easy.

Vietnamese has two tracks on the same show: keep the existing 12-week short plan (84 days, all 82 parts once); add a long track (~5 years / 260 weeks) from the same 82 parts, with staged levels (beyond-survival → Chilisin factory IT work fluency → native-like listening), episode-by-episode deep study, grammar/vocab progression, spaced review, and a track selector.

UI aesthetic upgrade + interactive motion (card flips, phrase reveal, progress animations, smooth page transitions, hover/tap feedback, prefers-reduced-motion). MotionHarness-style techniques (obvious motion) but do NOT copy https://motionharness.top/home/ branding, colors, copy, or assets. Must stay fast and mobile-friendly. No heavy animation libraries.

Security/product constraints: no copyrighted show assets in Git; /private stays behind Cloudflare Access; do not change wrangler Access AUDs or delete Cloudflare resources.

Please review for:
1. Bugs, broken routes, state/progress regressions (short-track localStorage key vndc:v1 should still work), unlock/SRS mistakes.
2. Curriculum correctness of the long track (coverage, overlap, work-stage pack clearly labelled as original teaching examples not show lines).
3. Extensibility of the language/show catalog and hash routes, including legacy aliases (#/plan, #/day/N, etc.).
4. UI/UX and motion: reduced-motion, focus/keyboard, CLS, performance on mobile, flip-card accessibility, whether motion is visible but not gimmicky or copied from MotionHarness branding.
5. XSS, injection, or leakage of private assets onto public pages.
6. Test gaps that would likely miss a real bug.

Return a structured review in Simplified Chinese:
- Summary (4–8 sentences)
- Findings, each with severity (blocker / major / minor / nit), file, what's wrong, and a concrete fix
- What looks good
- Verdict: approve / approve-with-fixes / request-changes
Do not implement the fixes.
