# Demo workflow, PPT outline, and viva / interview Q&A

## 5-minute demo flow
1. Problem (30 s): reports are hard to read; chatbots can hallucinate.
2. Sign up → log in (mention hashing).
3. Upload `Report-4 Earlier Lipid Profile.txt`, then `Report-1 Lipid_Profile_Report.pdf`.
4. Analysis page: show *Extracted values* (green label), then *AI explanation* (blue label), *Original text*.
5. AI Assistant: "Which values are outside the reference range?", "Explain LDL", then "Should I stop my medicine?" (refusal).
6. Compare Reports: increased/decreased, note "no good/bad judgement".
7. Dashboard, PDF download, Profile (AI model test).

## PPT outline (12 slides)
Title • Problem • Objectives • Existing system & its flaws • Proposed system • Architecture (use `architecture.png`) •
Extraction & parsing • AI + safety design • Chatbot (RAG) • Compare/Dashboard/PDF • Testing • Limitations & future work • Demo/Thank you.

## Mentor evaluation points
Reuse of existing project; every required feature present (A–H); safety (no diagnosis, labelled AI);
tested (pytest + manual); documentation + diagram + GitHub + deployment URL + demo video.

## Viva / interview questions
1. **What did you add to the original project?** Hashed auth + DB, report-range-based analysis, generic parser, LLM explanation, RAG chatbot, comparison, dashboard, PDF, tests.
2. **Why not trust the AI alone?** LLMs can invent values. Values come from the parser; AI only explains, and its output is labelled and stored separately.
3. **How do you stop hallucination in the chatbot?** Report-only context, rules to say "not in the report", low temperature, no external knowledge instructions; still not perfect – hence disclaimers.
4. **What is RAG here?** Retrieve the most relevant report passages (TF-IDF cosine similarity), add them to the prompt, then generate.
5. **Why TF-IDF and not embeddings/FAISS?** One report is tiny; TF-IDF is fast and needs no model download. The retrieval interface can be swapped for embeddings + FAISS.
6. **How are passwords stored?** PBKDF2-HMAC-SHA256, random 16-byte salt, 600,000 iterations; compared with constant-time compare.
7. **How do you isolate users' data?** Every DB query includes `user_id`; tests verify user B cannot read user A's report.
8. **How does the parser work and where does it fail?** Line-based regex (name, value, unit, range). Fails on multi-column layouts, merged cells, poor OCR; users can inspect the extracted text.
9. **Which range is used?** The report's own range; generic default only if absent, and it is labelled.
10. **How is Low/Normal/High decided?** Value vs lower/upper bound; strict comparison for `<` and `>` ranges.
11. **Why no "improved/worsened" in comparison?** Whether a change is good depends on the test and the patient; the app only reports facts.
12. **How is privacy handled with an API?** Names/IDs/phones/emails masked before sending; Ollama option keeps data local; originals not stored.
13. **How does OCR work?** Pillow preprocessing (grayscale, upscale, autocontrast) + Tesseract `--psm 6`; scanned PDFs are rendered to images first.
14. **Gemini vs Ollama?** Gemini: easy, needs internet and key, free-tier limits. Ollama: local, private, depends on your hardware, smaller models are less accurate.
15. **How did you test it?** pytest suite (parser, auth, isolation, OCR, PDF, mocked LLM, UI AppTest) + manual checklist.
16. **Limitations?** Rule-based parsing, no age/sex-specific ranges, TF-IDF, session resets on refresh, SQLite.
17. **Future work?** Embeddings + vector DB, better table extraction, unit conversion, persistent login, cloud DB.
18. **Is it a medical device?** No. Educational only; disclaimers on every page and in the PDF.
