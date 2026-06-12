from django.test.runner import DiscoverRunner
from django.apps import apps

class ManagedModelTestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        # Dynamically set managed=True on all models during testing
        # so that Django creates the tables in the test database.
        for model in apps.get_models():
            model._meta.managed = True
        super().setup_test_environment(**kwargs)
