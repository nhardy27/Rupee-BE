from django.core.management.base import BaseCommand
from api.Category.model import Category
from api.Type.model import Type


class Command(BaseCommand):
    help = "Seed default categories"

    def handle(self, *args, **kwargs):

        categories = [
            # Regular Expense Categories
            {"name": "Utilities/Bills", "type": "Expense", "material_icon": "receipt_long"},
            {"name": "Food", "type": "Expense", "material_icon": "dining"},
            {"name": "Transportation", "type": "Expense", "material_icon": "directions_bus"},
            {"name": "Health", "type": "Expense", "material_icon": "health_and_safety"},
            {"name": "Education /Stationery", "type": "Expense", "material_icon": "book"},
            {"name": "Personal & Lifestyle", "type": "Expense", "material_icon": "shopping_bag"},
            {"name": "Entertainment", "type": "Expense", "material_icon": "video_camera_back"},
            {"name": "Financial/EMI", "type": "Expense", "material_icon": "credit_card"},
            {"name": "Travel", "type": "Expense", "material_icon": "travel_explore"},
            {"name": "Miscellaneous/Others", "type": "Expense", "material_icon": "miscellaneous_services"},
            {"name": "Rent/Home Maintenance", "type": "Expense", "material_icon": "home"},
            
            # Regular Income Categories
            {"name": "Salary", "type": "Income", "material_icon": "work"},
            {"name": "Business", "type": "Income", "material_icon": "add_business"},
            {"name": "Freelance / Side Income", "type": "Income", "material_icon": "computer"},
            {"name": "Investment", "type": "Income", "material_icon": "savings"},
            {"name": "Income from any online Platform", "type": "Income", "material_icon": "wifi"},
            {"name": "Family Support", "type": "Income", "material_icon": "family_restroom"},
            {"name": "Gifts / Rewards", "type": "Income", "material_icon": "emoji_events"},
            {"name": "Rental", "type": "Income", "material_icon": "car_rental"},
            
            # Recurring Expense Categories
            {"name": "Rent / Home EMI", "type": "Expense Recurring (Regular Expenses)", "material_icon": "home"},
            {"name": "Electricity Bill", "type": "Expense Recurring (Regular Expenses)", "material_icon": "electric_bolt"},
            {"name": "Water Bill", "type": "Expense Recurring (Regular Expenses)", "material_icon": "water"},
            {"name": "Internet / WiFi", "type": "Expense Recurring (Regular Expenses)", "material_icon": "compass_calibration"},
            {"name": "Mobile Recharge", "type": "Expense Recurring (Regular Expenses)", "material_icon": "settings_cell"},
            {"name": "Subscriptions", "type": "Expense Recurring (Regular Expenses)", "material_icon": "subscriptions"},
            {"name": "Insurance Premium", "type": "Expense Recurring (Regular Expenses)", "material_icon": "personal_injury"},
            {"name": "Loan EMI", "type": "Expense Recurring (Regular Expenses)", "material_icon": "real_estate_agent"},
            {"name": "School / College Fees", "type": "Expense Recurring (Regular Expenses)", "material_icon": "school"},
            {"name": "Gym Membership", "type": "Expense Recurring (Regular Expenses)", "material_icon": "fitness_center"},
            {"name": "Maintenance Charges (Society)", "type": "Expense Recurring (Regular Expenses)", "material_icon": "build_circle"},
            {"name": "Staff Salary", "type": "Expense Recurring (Regular Expenses)", "material_icon": "group"},
            {"name": "Cloud / Software Subscription", "type": "Expense Recurring (Regular Expenses)", "material_icon": "cloud_circle"},
            
            # Recurring Income Categories
            {"name": "salary", "type": "Income Recurring (Regular Income)", "material_icon": "work"},
            {"name": "Rental Income", "type": "Income Recurring (Regular Income)", "material_icon": "car_rental"},
            {"name": "Interest Income", "type": "Income Recurring (Regular Income)", "material_icon": "assured_workload"},
            {"name": "SIP Returns / Dividends", "type": "Income Recurring (Regular Income)", "material_icon": "sip"},
            {"name": "Subscription-based Earnings", "type": "Income Recurring (Regular Income)", "material_icon": "subscriptions"},
            {"name": "Affiliate Income (Regular)", "type": "Income Recurring (Regular Income)", "material_icon": "paid"},
            {"name": "Freelance Retainer (Fixed clients)", "type": "Income Recurring (Regular Income)", "material_icon": "loyalty"},
            {"name": "Family support", "type": "Income Recurring (Regular Income)", "material_icon": "diversity_2"},
        ]

        for category in categories:

            type_obj = Type.objects.filter(name=category["type"]).first()

            if not type_obj:
                self.stdout.write(self.style.ERROR(f"Type '{category['type']}' not found"))
                continue

            obj, created = Category.objects.get_or_create(
                name=category["name"],
                type=type_obj,
                defaults={"material_icon": category["material_icon"]},
            )

            if created:
                self.stdout.write(self.style.SUCCESS(f"Created: {obj.name}"))
            else:
                self.stdout.write(self.style.WARNING(f"Already exists: {obj.name}"))

        self.stdout.write(self.style.SUCCESS("Category seeding completed"))