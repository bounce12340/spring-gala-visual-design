"""Allow python -m gala when the scripts directory is on PYTHONPATH."""
from .cli import main


raise SystemExit(main())
