"""Logs every request with a short ID, its result, and the time taken."""
import time
import uuid

from flask import g, request


def request_parameters():
    """Return the incoming parameters in a safe, readable log format."""
    parameters = request.args.to_dict(flat=False)
    if request.form:
        parameters["form"] = request.form.to_dict(flat=False)
    if request.is_json:
        parameters["json"] = request.get_json(silent=True)
    return parameters or "{}"


def register_request_logging(app):
    @app.before_request
    def log_request_started():
        """Log each incoming request with a short correlation ID."""
        g.request_id = uuid.uuid4().hex[:8]
        g.request_started_at = time.perf_counter()
        app.logger.info(
            "[request:%s] Started %s %s from %s parameters=%s",
            g.request_id,
            request.method,
            request.full_path.rstrip("?") or "/",
            request.remote_addr,
            request_parameters(),
        )

    @app.after_request
    def log_request_completed(response):
        """Log every response status, size, and elapsed duration."""
        elapsed_ms = (time.perf_counter() - g.request_started_at) * 1000
        app.logger.info(
            "[request:%s] Completed %s %s in %.1fms (%s bytes)",
            g.request_id,
            response.status,
            request.path,
            elapsed_ms,
            response.calculate_content_length() or 0,
        )
        return response

    @app.teardown_request
    def log_request_exception(exception):
        """Include a traceback whenever a request ends with an unhandled error."""
        if exception is not None:
            request_id = getattr(g, "request_id", "unknown")
            app.logger.error(
                "[request:%s] Failed %s %s",
                request_id,
                request.method,
                request.path,
                exc_info=(type(exception), exception, exception.__traceback__),
            )
