"""
HR Email Automation Backend
Run: pip install flask flask-cors anthropic pandas openpyxl
Then: python app.py
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import anthropic
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
import time
from openai import OpenAI


app = Flask(__name__)
CORS(app)

RESUME_TEXT = """
Name: Snehal Bhatnagar
Email: bhatnagarsnehal03@gmail.com | Phone: 7093881263

PROFESSIONAL SUMMARY
Detail-oriented Data Engineer with hands-on experience in designing, developing, and deploying scalable data pipelines and ETL workflows using PySpark, Azure Data Factory, Databricks, and Microsoft Fabric within medallion architecture. Proven track record in optimizing data processing efficiency by 37%, implementing data validation frameworks, automating deployment via Azure DevOps CI/CD, and integrating data from diverse sources including REST APIs. Microsoft Certified in Fabric Data Engineering. Eligible to work in both USA and India with no restrictions.

EDUCATION
Malaviya National Institute of Technology (MNIT) Jaipur, Rajasthan
B.Tech in Computer Science and Engineering | Dec 2020 – Jun 2024 | CGPA: 7.36/10

EXPERIENCE
MAQ Software, Hyderabad — Software Engineer 1 (Data Engineer) | Aug 2024 – Present
- Developed data pipelines in medallion architecture using Microsoft Fabric and Azure Data Factory, increasing data processing efficiency by 37%
- Implemented Azure CI/CD build and release pipelines for code quality and validation
- Performed PySpark and Spark SQL optimizations increasing solution efficiency by 20%
- Implemented data validation pipelines with 98% success rate in catching anomalies
- Used Azure DevOps for version control and collaboration

MAQ Software — Associate Software Engineer | Feb 2024 – Aug 2024
- R&D on Microsoft Fabric Private Preview features with direct feedback to Microsoft
- Created demos for Snowflake migrations into Fabric, real-time streaming with Kafka and Spark
- Implemented automated alerts and dashboards in Power BI
- Received Spot Award for outstanding contributions

Apware, Hyderabad — Software Development Engineering Intern | Jun 2023 – Jul 2023
- Worked with SQL databases and developed backend APIs

SKILLS
Programming: Python, PySpark, Spark SQL, T-SQL, SQL, Java, JavaScript, Node.js, React.js, C++
Tools: Microsoft Fabric, Azure Data Factory, Azure DevOps, Databricks, Power BI, Azure Synapse, Delta Lakehouse, Kafka, Pandas, NumPy

CERTIFICATIONS
- Microsoft Certified: Fabric Data Engineer Associate (May 2025)
- Microsoft Certified: Fabric Analytics Engineer Associate (May 2024)
- Microsoft Certified: Azure Fundamentals (Jul 2022)
- Microsoft Certified: Azure Data Fundamentals (Aug 2021)
- Microsoft Certified: Azure AI Fundamentals (Jun 2021)
"""


def generate_email_with_openai(hr_name: str, hr_title: str, company: str, api_key: str) -> dict:
    client = OpenAI(
        base_url="https://abmyaifoubdry.openai.azure.com/openai/v1",
        api_key=api_key
    )

    prompt = f"""You are helping Snehal Bhatnagar, a Data Engineer, write a personalized cold outreach email to an HR professional.

HR Details:
- Name: {hr_name}
- Title: {hr_title}
- Company: {company}

Snehal's Resume:
{RESUME_TEXT}

Write a concise, professional, and personalized cold outreach email.

Rules:
1. Address the HR by first name only
2. Mention the company name naturally
3. Highlight 2-3 relevant skills/experiences
4. Keep under 180 words
5. Sound human, confident, not robotic
6. Clearly mention Snehal is an immediate joiner
7. End with a clear call to action
8. No filler phrases like "I hope this email finds you well
9. The subject should mention that Snehal is an immediate joiner and that he is actively seeking new opportunities"

Return ONLY JSON:
{{
  "subject": "email subject",
  "body": "email body"
}}
"""

    response = client.chat.completions.create(
        model="gpt-4o",  # ✅ this is your deployment name
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=300
    )

    raw = response.choices[0].message.content.strip()

    # Debug print (keep for now)
    print("RAW RESPONSE:", raw)

    # Clean JSON if wrapped in markdown
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    raw = raw.strip()

    return json.loads(raw)

def send_email_via_gmail(sender_email: str, sender_password: str, recipient_email: str,
                          subject: str, body: str) -> bool:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = recipient_email
    msg.attach(MIMEText(body, "plain"))
    
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, recipient_email, msg.as_string())
    return True


@app.route("/api/generate", methods=["POST"])
def generate():
    data = request.json
    try:
        result = generate_email_with_openai(
            hr_name=data["hr_name"],
            hr_title=data["hr_title"],
            company=data["company"],
            api_key=data["claude_api_key"]
        )
        return jsonify({"success": True, "subject": result["subject"], "body": result["body"]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/send", methods=["POST"])
def send():
    data = request.json
    try:
        send_email_via_gmail(
            sender_email=data["sender_email"],
            sender_password=data["sender_password"],
            recipient_email=data["recipient_email"],
            subject=data["subject"],
            body=data["body"]
        )
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/batch", methods=["POST"])
def batch():
    """Generate + send emails for a batch of HRs with delay between each."""
    data = request.json
    hrs = data["hrs"]  # list of {name, email, title, company}
    claude_api_key = data["claude_api_key"]
    sender_email = data["sender_email"]
    sender_password = data["sender_password"]
    delay = data.get("delay_seconds", 10)

    results = []
    for hr in hrs:
        result = {"email": hr["Email"], "name": hr["Name"]}
        try:
            email_data = generate_email_with_openai(
                hr_name=hr["Name"],
                hr_title=hr.get("Title", "HR"),
                company=hr["Company"],
                api_key=claude_api_key
            )
            send_email_via_gmail(
                sender_email=sender_email,
                sender_password=sender_password,
                recipient_email=hr["Email"],
                subject=email_data["subject"],
                body=email_data["body"]
            )
            result["status"] = "sent"
            result["subject"] = email_data["subject"]
        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)
        
        results.append(result)
        time.sleep(delay)

    return jsonify({"success": True, "results": results})


if __name__ == "__main__":
    print("🚀 HR Email Automation Backend running at http://localhost:5000")
    app.run(debug=True, port=5000)
