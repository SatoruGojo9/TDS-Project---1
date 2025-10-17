# LLM Code Deployment Project

This project implements an API service that can build, deploy, and update web applications based on provided requirements using LLM assistance.

## Features

- Accepts JSON requests with app requirements
- Uses OpenAI's GPT models to generate web applications
- Creates and manages GitHub repositories
- Deploys applications to GitHub Pages
- Notifies evaluation APIs with repository details
- Handles application updates for round 2 requests

## Setup

1. Clone this repository
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Create a `.env` file based on `.env.example` and add your:
   - OpenAI API key
   - GitHub personal access token
   - User secret (as provided in the Google Form)
4. Run the application:
   ```
   python app.py
   ```

## API Endpoints

### POST /api/request

Accepts JSON requests with the following structure:

```json
{
  "email": "student@example.com",
  "secret": "your_secret",
  "task": "task-id",
  "round": 1,
  "nonce": "nonce-value",
  "brief": "App requirements description",
  "checks": [
    "Check 1",
    "Check 2"
  ],
  "evaluation_url": "https://example.com/notify",
  "attachments": [
    {
      "name": "filename.ext",
      "url": "data:mime/type;base64,..."
    }
  ]
}
```

## Workflow

1. The API receives a request with app requirements
2. It verifies the provided secret
3. For round 1:
   - Generates app code using LLM
   - Creates a GitHub repository
   - Deploys to GitHub Pages
   - Notifies the evaluation API
4. For round 2:
   - Updates existing app based on new requirements
   - Redeploys to GitHub Pages
   - Notifies the evaluation API

## License

MIT License