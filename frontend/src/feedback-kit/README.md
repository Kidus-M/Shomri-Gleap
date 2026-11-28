# Feedback kit (Vue)

Copy this folder into another Vue 3 project to add the widget and the team hub.
It talks to the FastAPI `feedback_kit` package (see `backend/feedback_kit`).

## Setup

1. Copy `src/feedback-kit/` into the project.
2. Install: `npm i lucide-vue-next rrweb@2.0.0-alpha.4 rrweb-player@1.0.0-alpha.4 modern-screenshot`
3. Backend: copy `backend/feedback_kit/` into the FastAPI project, `pip install fastapi anthropic httpx`, then:

   ```python
   from feedback_kit import FeedbackSettings, create_feedback_router
   from feedback_kit.env import load_env

   load_env(".env")
   app.include_router(create_feedback_router(FeedbackSettings(
       data_dir=".feedback-data",
       assistant_name="Acme assistant",
       knowledge_base="- Facts the AI may use…",
       seed_demo_data=False,
   )), prefix="/api/feedback")
   ```

4. Render the widget once, in the signed-in layout:

   ```vue
   <FeedbackWidget :user="{ id, name, email }" team-name="Acme support" :custom-data="{ appVersion: '1.2.0' }" />
   ```

   Open it from anywhere with `openFeedback("bug" | "idea" | "support" | "help" | "reports" | "news")` from `widget/open.ts`.

5. Hub pages need Vue Router and Tailwind v4. Add `@import "./feedback-kit/hub/theme.css";`
   after `@import "tailwindcss";`, then use `BugBoard`, `BugDetail`, `IdeasBoard`,
   `SupportInbox`, `HelpContent` and `HubOverview` on your own routes.

The widget itself uses plain CSS (`widget/widget.css`); override the `--fk-*`
variables on `.fk-root` to match another brand. Add `class="fk-ignore"` to any
element that must never be recorded or screenshotted.
