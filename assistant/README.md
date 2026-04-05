# Snowy.ai Static Interface

This project now runs as a static `index.html` page with plain CSS and JavaScript so it can be opened directly with Live Server.

## Open Locally

1. Open the `assistant` folder in VS Code.
2. Start Live Server on `index.html`.
3. Use the page directly in the browser.

## Optional Backend Hook

If you want the page to call a real backend, define a global config before `assets/app.js` loads:

```html
<script>
  window.SNOWY_AI_CONFIG = {
    endpoint: "http://127.0.0.1:8000/chat"
  };
</script>
```

The page will send:

```json
{
  "message": "latest user message",
  "history": [],
  "options": {
    "useSearch": false
  }
}
```

If no endpoint is configured, the page uses a local fallback reply engine so the UI remains usable.
