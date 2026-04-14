from fastmcp import FastMCP
import database

# Initialize DB on import
database.init_db()

mcp = FastMCP(name="gas-tracker")

@mcp.tool()
def mark_my_turn_done(name: str, notes: str = "", date_str: str = None) -> str:
    """Log that a flatmate filled the gas cylinder. Use date_str (YYYY-MM-DD) for historical records."""
    return database.log_refill(name, notes, date_str)

@mcp.tool()
def whos_turn() -> str:
    """Return whose turn it is to fill the gas cylinder next."""
    return database.get_current_turn()

@mcp.tool()
def skip_turn(name: str, reason: str = "") -> str:
    """Skip a flatmate's upcoming turn (e.g. they're travelling)."""
    return database.log_skip(name, reason)

@mcp.tool()
def swap_turns(name_a: str, name_b: str) -> str:
    """Permanently swap two flatmates' positions in the rotation."""
    return database.swap_positions(name_a, name_b)

@mcp.tool()
def show_history(limit: int = 10) -> str:
    """Show the last N gas refill events."""
    return database.get_history(limit)

@mcp.tool()
def show_rotation() -> str:
    """Show the full rotation order with stats for each flatmate."""
    return database.get_rotation()

if __name__ == "__main__":
    mcp.run()
