"""XORAZMIY AI ROBOT - CHEST DISPLAY SERVER (Backwards Compatibility Wrapper)

Bu fayl ui/server.py ga yo'naltiradi.
"""

from ui.server import (
    app,
    manager,
    set_robot_orchestrator,
    ConnectionManager,
)

# Qadimgi nomlar bilan ham moslik
def set_robot_instance(robot):
    set_robot_orchestrator(robot)
