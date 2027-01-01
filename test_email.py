from api.services.email_service import send_email

send_email(
    to_email="neekha777.nj@gmail.com",
    subject="DietSol - Email Configuration Test",
    html_content="""
        <h2>Welcome to DietSol!</h2>
        <p>Your email service is successfully configured.</p>
        <p>This is a test email from DietSol Backend.</p>
    """
)

print("Test email sent successfully!")