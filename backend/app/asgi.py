from .main import create_app

# ASGI app for production/runtime. Registers routes (including /leaks).
app = create_app(register_routes=True)
