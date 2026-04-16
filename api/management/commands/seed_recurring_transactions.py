from django.core.management.base import BaseCommand
from api.RecurringTransaction.model import RecurringTransaction
from api.User.model import CustomUser
from api.Type.model import Type
from api.Category.model import Category
from api.PaymentMethod.model import PaymentMethod
from datetime import date, timedelta
from decimal import Decimal
import random


class Command(BaseCommand):
    help = "Seed recurring transactions"

    def add_arguments(self, parser):
        parser.add_argument("n", type=int, nargs='?', default=5, help="Number of recurring transactions to create")

    def handle(self, *args, **kwargs):
        n = kwargs.get("n", 5)

        # Get required objects
        users = list(CustomUser.objects.all())
        types = list(Type.objects.all())
        categories = list(Category.objects.all())
        payment_methods = list(PaymentMethod.objects.all())

        if not all([users, types, categories, payment_methods]):
            self.stdout.write(self.style.ERROR("Required data not found. Please run other seed commands first."))
            return

        frequencies = ["daily", "weekly", "monthly", "yearly", "quarterly"]
        
        for i in range(n):
            recurring_transaction = RecurringTransaction.objects.create(
                user=random.choice(users),
                type=random.choice(types),
                category=random.choice(categories),
                payment_method=random.choice(payment_methods),
                amount=Decimal(str(random.uniform(100, 5000))).quantize(Decimal('0.01')),
                frequency=random.choice(frequencies),
                start_date=date.today() - timedelta(days=random.randint(1, 30)),
                next_run_date=date.today() + timedelta(days=random.randint(1, 30)),
                description=f"Recurring transaction {i+1}",
                is_active=True
            )
            
            self.stdout.write(self.style.SUCCESS(f"Created RecurringTransaction: {recurring_transaction}"))

        self.stdout.write(self.style.SUCCESS("Recurring transactions seeding completed"))