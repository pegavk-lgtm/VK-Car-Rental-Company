# VK Car Rental demo materials

[Presenter guide in Word](VK-Car-Rental-Presenter-Guide.docx) · [Narrated walkthrough in MP4](VK-Car-Rental-Walkthrough.mp4)

Download the video for full HD playback with optional English subtitles. It shows the local application with synthetic Chicago rental data. The guide includes a five-minute presentation plan and a technical reference.

| Video time | What to show |
| --- | --- |
| 0:00 | Filter Overview to O’Hare SUVs for 2025. Compare utilization with the final day’s fleet status and inspect both CSV views. |
| 0:44 | Explore Evaluation scores and the 31.67% precision ceiling for this test set. |
| 1:09 | Compare two answers to the same SUV question. Check the ranked pages against the citations. |
| 1:33 | Apply a configuration for this session and restore the recommendation. |
| 1:44 | Ask VK about the rate and deposit. Open the sources and ask a follow-up about Economy. |

## Short live demo in 90 seconds

**0–20 seconds**

Show Overview. “VK tracks 96 cars across three Chicago branches. I’ll select Midway and the SUV class. The line chart now shows income and operating costs for this group. The donut counts vehicles on the final date.”

**20–45 seconds**

Open Ask VK and select the SUV example. “The assistant checks the deposit policy and the rate card. Each sentence comes from a specific page. I can open the two sources to see the surrounding text.” Expand each citation.

**45–65 seconds**

Ask “Can I return after hours?” with All selected. Then select O'Hare and ask again. “A branch matters here. The assistant asks for clarification before using local instructions.” Ask about a pet cleaning fee to demonstrate refusal.

**65–80 seconds**

Open Evaluation and switch to Prompt v1. Inspect the failed cases. “This earlier approach sometimes missed the second source. We measure those omissions separately from whether a sentence is copied faithfully.”

**80–90 seconds**

If tracing is configured, show a redacted session in Langfuse. “I can inspect retrieval and evidence checks without recording the customer's words.” Keep credentials and account settings off screen.
