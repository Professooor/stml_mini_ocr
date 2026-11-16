def success(data=None, message="OK"):
    """Build the standard success envelope."""
    return {"success": True, "message": message, "data": data}
