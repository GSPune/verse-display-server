"""The page that shows the current PDF page on a projector or TV."""
from flask import Response, abort, jsonify, render_template, request

import config
from controllers.application_controller import wants_state
from services import pdf_service, presentation_service


def display():
    presentation = presentation_service.load_presentation()
    if wants_state():
        return jsonify(html=render_template("partials/presentation_display.html", presentation=presentation))
    return render_template(
        "presentation_display.html",
        presentation=presentation,
        websocket_port=config.WEBSOCKET_PORT,
    )


def page_image(presentation_id, page):
    """Send a picture of a page. Only PDFs in the history can be seen."""
    try:
        presentation = presentation_service.find_presentation(presentation_id)
        image = pdf_service.page_image(presentation["path"], page, request.args.get("size", 960, type=int))
    except ValueError as e:
        abort(404, str(e))
    response = Response(image, mimetype="image/png")
    # The address includes the file's version, so a changed file gets a new one.
    response.cache_control.private = True
    response.cache_control.max_age = 86400
    return response
