from django.db import IntegrityError, transaction
from django.test import TestCase

from task.models import Task


class TaskUserRequiredTests(TestCase):
    def test_task_cannot_be_created_without_user(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Task.objects.create(title="orphan")
