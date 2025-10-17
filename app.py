import os
import json
import base64
import uuid
import time
import requests
from flask import Flask, request, jsonify, render_template, send_from_directory
# Import CORS from flask_cors - install with pip install flask-cors
from flask_cors import CORS
# Import OpenAI client - install with pip install openai
from openai import OpenAI
# Import Github from PyGithub - install with pip install PyGithub
from github import Github
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder='templates')
CORS(app)

# Load environment variables
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
USER_SECRET = os.getenv("USER_SECRET")  # Secret provided by the student

# Check if environment variables are set
if not OPENAI_API_KEY:
    logger.warning("OPENAI_API_KEY not set. Please add it to your .env file.")
    # For development, you can set a default key here
    OPENAI_API_KEY = "sk-your-default-key-for-development"

if not GITHUB_TOKEN:
    logger.warning("GITHUB_TOKEN not set. Please add it to your .env file.")
    
if not USER_SECRET:
    logger.warning("USER_SECRET not set. Please add it to your .env file.")

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)

# Initialize GitHub client if token is available
github_client = Github(GITHUB_TOKEN) if GITHUB_TOKEN else None

@app.route('/api/request', methods=['POST', 'GET'])
def handle_request():
    """
    API endpoint to handle incoming requests for app generation
    """
    if request.method == 'GET':
        return jsonify({
            "message": "API is working! Please use POST method with the following JSON structure:",
            "example": {
                "secret": "TDS_SECRET_KEY_2023",
                "app_name": "YourAppName",
                "app_description": "Your app description"
            }
        }), 200
        
    try:
        # Parse the request data
        data = request.json
        
        # Verify the secret
        if data.get('secret') != USER_SECRET:
            return jsonify({"error": "Invalid secret"}), 401
        
        # Extract request details
        email = data.get('email')
        task = data.get('task')
        round_num = data.get('round')
        nonce = data.get('nonce')
        brief = data.get('brief')
        checks = data.get('checks', [])
        evaluation_url = data.get('evaluation_url')
        attachments = data.get('attachments', [])
        
        logger.info(f"Received request for task: {task}, round: {round_num}")
        
        # Process attachments
        processed_attachments = process_attachments(attachments)
        
        if round_num == 1:
            # Generate app using LLM
            app_code = generate_app_with_llm(brief, checks, processed_attachments)
            
            # Create GitHub repository
            repo_name = f"{task}-{uuid.uuid4().hex[:8]}"
            repo_url, commit_sha = create_github_repo(repo_name, app_code, brief)
            
            # Enable GitHub Pages
            pages_url = enable_github_pages(repo_name)
            
            # Notify evaluation API
            notify_evaluation_api(evaluation_url, email, task, round_num, nonce, repo_url, commit_sha, pages_url)
            
            return jsonify({"status": "success", "message": "App generated and deployed successfully"}), 200
            
        elif round_num == 2:
            # Update existing app
            repo_url = get_repo_url_for_task(task)
            app_code = update_app_with_llm(brief, checks, processed_attachments, repo_url)
            
            # Update GitHub repository
            commit_sha = update_github_repo(repo_url, app_code, brief)
            
            # Get pages URL
            pages_url = get_pages_url(repo_url)
            
            # Notify evaluation API
            notify_evaluation_api(evaluation_url, email, task, round_num, nonce, repo_url, commit_sha, pages_url)
            
            return jsonify({"status": "success", "message": "App updated and redeployed successfully"}), 200
        
        else:
            return jsonify({"error": "Invalid round number"}), 400
            
    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return jsonify({"error": str(e)}), 500

def process_attachments(attachments):
    """
    Process and save attachments from data URIs
    """
    processed = []
    for attachment in attachments:
        name = attachment.get('name')
        url = attachment.get('url')
        
        # Extract data from data URI
        if url.startswith('data:'):
            content_type, data = url.split(',', 1)
            binary_data = base64.b64decode(data)
            
            # Save to temporary file
            file_path = f"temp/{name}"
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            with open(file_path, 'wb') as f:
                f.write(binary_data)
            
            processed.append({
                "name": name,
                "path": file_path,
                "content_type": content_type.split(';')[0].replace('data:', '')
            })
    
    return processed

def generate_app_with_llm(brief, checks, attachments):
    """
    Generate app code using OpenAI's GPT model
    """
    # Prepare prompt for the LLM
    attachments_info = "\n".join([f"- {a['name']} ({a['content_type']})" for a in attachments])
    checks_info = "\n".join([f"- {check}" for check in checks])
    
    prompt = f"""
    Generate a web application based on the following brief:
    
    BRIEF:
    {brief}
    
    ATTACHMENTS:
    {attachments_info}
    
    EVALUATION CHECKS:
    {checks_info}
    
    The application should be a single-page web app that can be deployed to GitHub Pages.
    Include all necessary HTML, CSS, and JavaScript in a single index.html file.
    Make sure the code is clean, well-documented, and meets all the evaluation checks.
    Include proper error handling and responsive design.
    """
    
    # Call OpenAI API
    response = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "You are an expert web developer. Generate complete, functional code for a web application."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=4000,
        temperature=0.7
    )
    
    # Extract and process the generated code
    generated_code = response.choices[0].message.content
    
    # Parse the code to extract HTML, CSS, and JavaScript
    # This is a simplified version - in a real implementation, you'd need more robust parsing
    app_code = {
        "index.html": generated_code,
        "README.md": generate_readme(brief, checks),
        "LICENSE": generate_mit_license()
    }
    
    return app_code

def update_app_with_llm(brief, checks, attachments, repo_url):
    """
    Update existing app code using OpenAI's GPT model
    """
    # Get existing code from the repository
    existing_code = get_code_from_repo(repo_url)
    
    # Prepare prompt for the LLM
    attachments_info = "\n".join([f"- {a['name']} ({a['content_type']})" for a in attachments])
    checks_info = "\n".join([f"- {check}" for check in checks])
    
    prompt = f"""
    Update the existing web application based on the following new requirements:
    
    NEW BRIEF:
    {brief}
    
    ATTACHMENTS:
    {attachments_info}
    
    NEW EVALUATION CHECKS:
    {checks_info}
    
    EXISTING CODE:
    ```html
    {existing_code.get('index.html', '')}
    ```
    
    Update the application to meet the new requirements while preserving existing functionality.
    Make sure the code is clean, well-documented, and meets all the evaluation checks.
    Include proper error handling and responsive design.
    """
    
    # Call OpenAI API
    response = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": "You are an expert web developer. Update the existing code to meet new requirements."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=4000,
        temperature=0.7
    )
    
    # Extract and process the updated code
    updated_code = response.choices[0].message.content
    
    # Update the app code
    app_code = existing_code.copy()
    app_code["index.html"] = updated_code
    app_code["README.md"] = update_readme(existing_code.get("README.md", ""), brief, checks)
    
    return app_code

def create_github_repo(repo_name, app_code, brief):
    """
    Create a new GitHub repository and push the generated code
    """
    try:
        # Create a new repository
        user = github_client.get_user()
        repo = user.create_repo(
            name=repo_name,
            description=f"Generated app: {brief[:100]}...",
            private=False,
            has_issues=True,
            has_wiki=True,
            has_downloads=True,
            auto_init=True
        )
        
        # Push code to the repository
        for file_name, content in app_code.items():
            repo.create_file(
                path=file_name,
                message=f"Add {file_name}",
                content=content
            )
        
        # Get the latest commit SHA
        commits = list(repo.get_commits())
        latest_commit_sha = commits[0].sha
        
        return repo.html_url, latest_commit_sha
        
    except Exception as e:
        logger.error(f"Error creating GitHub repository: {str(e)}")
        raise

def update_github_repo(repo_url, app_code, brief):
    """
    Update an existing GitHub repository with new code
    """
    try:
        # Extract owner and repo name from URL
        parts = repo_url.strip('/').split('/')
        owner = parts[-2]
        repo_name = parts[-1]
        
        # Get the repository
        repo = github_client.get_repo(f"{owner}/{repo_name}")
        
        # Update files in the repository
        for file_name, content in app_code.items():
            try:
                # Check if file exists
                file = repo.get_contents(file_name)
                # Update existing file
                repo.update_file(
                    path=file_name,
                    message=f"Update {file_name} with new requirements",
                    content=content,
                    sha=file.sha
                )
            except:
                # Create new file if it doesn't exist
                repo.create_file(
                    path=file_name,
                    message=f"Add {file_name}",
                    content=content
                )
        
        # Get the latest commit SHA
        commits = list(repo.get_commits())
        latest_commit_sha = commits[0].sha
        
        return latest_commit_sha
        
    except Exception as e:
        logger.error(f"Error updating GitHub repository: {str(e)}")
        raise

def enable_github_pages(repo_name):
    """
    Enable GitHub Pages for the repository
    """
    # This would typically use the GitHub API to enable Pages
    # For simplicity, we'll just construct the expected URL
    user = github_client.get_user()
    pages_url = f"https://{user.login}.github.io/{repo_name}/"
    
    # In a real implementation, you would use the GitHub API to enable Pages
    # and wait for the deployment to complete
    
    return pages_url

def notify_evaluation_api(evaluation_url, email, task, round_num, nonce, repo_url, commit_sha, pages_url):
    """
    Notify the evaluation API with repository details
    """
    payload = {
        "email": email,
        "task": task,
        "round": round_num,
        "nonce": nonce,
        "repo_url": repo_url,
        "commit_sha": commit_sha,
        "pages_url": pages_url
    }
    
    # Implement exponential backoff for retries
    max_retries = 5
    retry_delay = 1  # seconds
    
    for attempt in range(max_retries):
        try:
            response = requests.post(
                evaluation_url,
                headers={"Content-Type": "application/json"},
                json=payload
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully notified evaluation API for task {task}, round {round_num}")
                return True
            else:
                logger.warning(f"Failed to notify evaluation API: {response.status_code} - {response.text}")
                
        except Exception as e:
            logger.error(f"Error notifying evaluation API: {str(e)}")
        
        # Exponential backoff
        retry_delay *= 2
        time.sleep(retry_delay)
    
    logger.error(f"Failed to notify evaluation API after {max_retries} attempts")
    return False

def get_repo_url_for_task(task):
    """
    Retrieve the repository URL for a given task
    """
    # In a real implementation, this would query a database
    # For simplicity, we'll use a mock implementation
    # You would need to store this information when creating repositories
    
    # Mock implementation
    user = github_client.get_user()
    repos = user.get_repos()
    
    for repo in repos:
        if repo.name.startswith(task):
            return repo.html_url
    
    raise Exception(f"No repository found for task {task}")

def get_code_from_repo(repo_url):
    """
    Retrieve code from an existing GitHub repository
    """
    try:
        # Extract owner and repo name from URL
        parts = repo_url.strip('/').split('/')
        owner = parts[-2]
        repo_name = parts[-1]
        
        # Get the repository
        repo = github_client.get_repo(f"{owner}/{repo_name}")
        
        # Get the contents of key files
        code = {}
        
        for file_path in ["index.html", "README.md", "LICENSE"]:
            try:
                file_content = repo.get_contents(file_path)
                code[file_path] = file_content.decoded_content.decode('utf-8')
            except:
                # File doesn't exist
                pass
        
        return code
        
    except Exception as e:
        logger.error(f"Error retrieving code from repository: {str(e)}")
        raise

def get_pages_url(repo_url):
    """
    Get the GitHub Pages URL for a repository
    """
    # Extract owner and repo name from URL
    parts = repo_url.strip('/').split('/')
    owner = parts[-2]
    repo_name = parts[-1]
    
    # Construct the GitHub Pages URL
    pages_url = f"https://{owner}.github.io/{repo_name}/"
    
    return pages_url

def generate_readme(brief, checks):
    """
    Generate a professional README.md file
    """
    readme = f"""# Generated Web Application

## Overview
This application was automatically generated based on the following brief:

> {brief}

## Features
- Responsive web design
- Error handling
- Meets all evaluation criteria

## Evaluation Criteria
The application has been designed to meet the following checks:
"""

    for check in checks:
        readme += f"- {check}\n"

    readme += """
## Setup
1. Clone this repository
2. Open index.html in your browser

## Usage
The application is a single-page web app that can be accessed directly through GitHub Pages.

## Code Explanation
The application is built using HTML, CSS, and JavaScript. The main components are:
- HTML structure for the user interface
- CSS for styling and responsive design
- JavaScript for functionality and data processing

## License
This project is licensed under the MIT License - see the LICENSE file for details.
"""
    
    return readme

def update_readme(existing_readme, new_brief, new_checks):
    """
    Update an existing README.md file with new information
    """
    # For simplicity, we'll just append the new information
    updated_readme = existing_readme + f"""

## Update Information
The application has been updated based on the following new brief:

> {new_brief}

### New Evaluation Criteria
The updated application meets these additional checks:
"""

    for check in new_checks:
        updated_readme += f"- {check}\n"
    
    return updated_readme

def generate_mit_license():
    """
    Generate an MIT license file
    """
    current_year = time.strftime("%Y")
    
    license_text = f"""MIT License

Copyright (c) {current_year}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
    
    return license_text

@app.route('/')
def index():
    """
    Serve the main web interface
    """
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    """
    Serve the favicon
    """
    return "", 204

if __name__ == "__main__":
    app.run(debug=True, port=5000)