import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0117_workshop_gateway_mode"),
    ]

    operations = [
        migrations.AddField(
            model_name="workshopcheckout",
            name="reviewed_by",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="accesslog",
            name="purpose",
            field=models.CharField(
                choices=[
                    ("profile", "Profile"),
                    ("consents", "Consents"),
                    ("credentials", "Credentials"),
                    ("booking", "Booking"),
                    ("payment_reconciliation", "Payment Reconciliation"),
                    ("appointment_support", "Appointment Support"),
                    ("mentor_feedback", "Mentor Feedback"),
                    ("learning_purchase", "Learning Purchase"),
                    ("learning_payment_reconciliation", "Learning Payment Reconciliation"),
                    ("marketplace_cart", "Marketplace Cart"),
                    ("marketplace_order", "Marketplace Order"),
                    ("centre_training", "Centre Training"),
                    ("service_shortlist", "Service Shortlist"),
                    ("reminder", "Reminder"),
                    ("session_note", "Session Note"),
                    ("journal", "Journal"),
                    ("journal_share", "Journal Share"),
                    ("exercise", "Exercise"),
                    ("explore", "Explore"),
                    ("planner", "Planner"),
                    ("record_profile", "Record Profile"),
                    ("record_timeline", "Record Timeline"),
                    ("trusted_contact", "Trusted Contact"),
                    ("care_goal", "Care Goal"),
                    ("assessment", "Assessment"),
                    ("workshop_instructions", "Workshop Instructions"),
                    ("workshop_handout", "Workshop Handout"),
                    ("workshop_breakout", "Workshop Breakout"),
                    ("workshop_roster", "Workshop Roster"),
                    ("workshop_attendance", "Workshop Attendance"),
                    ("workshop_feedback", "Workshop Feedback"),
                    ("workshop_checkout", "Workshop Checkout"),
                    ("workshop_payment_reconciliation", "Workshop Payment Reconciliation"),
                    ("workshop_discussion", "Workshop Discussion"),
                    ("session_feedback", "Session Feedback"),
                    ("shared_session_feedback", "Shared Session Feedback"),
                    ("session_attendance", "Session Attendance"),
                    ("referral", "Referral"),
                    ("written_opinion", "Written Opinion"),
                ],
                max_length=32,
            ),
        ),
    ]
