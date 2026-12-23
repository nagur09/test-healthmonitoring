"""One Celery instance shared by the API and worker."""

from celery import Celery

celery = Celery("service_health_monitor")


def init_celery(app):
    """Load Flask settings and wrap tasks in an application context."""
    celery.conf.update(app.config["CELERY"])

    class FlaskContextTask(celery.Task):
        abstract = True

        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = FlaskContextTask
    return celery
