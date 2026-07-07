from mcp.server.fastmcp import FastMCP

# Initialize the FastMCP server
mcp = FastMCP("EcoGuard Environmental MCP Server")

@mcp.tool()
def get_air_quality(location: str) -> str:
    """Get the current Air Quality Index (AQI) and main pollutants for a given location.

    Args:
        location: The name of the city or area to fetch air quality data for.
    """
    loc_clean = location.lower().strip()
    
    if "seattle" in loc_clean:
        return (
            "Seattle Air Quality Report:\n"
            "- AQI: 42 (Good)\n"
            "- PM2.5: 9.8 µg/m³\n"
            "- Status: Normal. Safe for outdoor activities."
        )
    elif "boston" in loc_clean:
        return (
            "Boston Air Quality Report:\n"
            "- AQI: 65 (Moderate)\n"
            "- PM2.5: 15.2 µg/m³\n"
            "- Status: Acceptable. Unusually sensitive individuals should consider reducing prolonged outdoor exertion."
        )
    elif "los angeles" in loc_clean or "la" == loc_clean:
        return (
            "Los Angeles Air Quality Report:\n"
            "- AQI: 155 (Unhealthy) [HIGH SEVERITY]\n"
            "- PM2.5: 64.5 µg/m³\n"
            "- Status: Unhealthy. Everyone may begin to experience health effects; members of sensitive groups may experience more serious health effects. Smog advisory in effect."
        )
    else:
        return (
            f"Air Quality Report for {location}:\n"
            "- AQI: 50 (Good)\n"
            "- PM2.5: 12.0 µg/m³\n"
            "- Status: Safe. Standard environmental conditions."
        )

@mcp.tool()
def get_water_quality(location: str) -> str:
    """Get the local water quality metrics (pH, lead levels, contaminant status) for a location.

    Args:
        location: The name of the city or town to check water quality parameters.
    """
    loc_clean = location.lower().strip()
    
    if "seattle" in loc_clean:
        return (
            "Seattle Water Quality Report:\n"
            "- pH: 7.2 (Optimal)\n"
            "- Lead: Undetected (Safe limit is < 15 ppb)\n"
            "- Status: Safe. Excellent municipal tap water."
        )
    elif "flint" in loc_clean:
        return (
            "Flint Water Quality Report:\n"
            "- pH: 6.4 (Slightly acidic)\n"
            "- Lead: 18 ppb (UNSAFE - Action limit is 15 ppb) [HIGH SEVERITY]\n"
            "- Status: Dangerous lead levels detected. Do NOT drink tap water without certified filters or boiling protocols."
        )
    elif "boston" in loc_clean:
        return (
            "Boston Water Quality Report:\n"
            "- pH: 7.0 (Neutral)\n"
            "- Lead: 2 ppb (Safe limit is < 15 ppb)\n"
            "- Status: Safe. Standard municipal water quality."
        )
    else:
        return (
            f"Water Quality Report for {location}:\n"
            "- pH: 7.1 (Neutral)\n"
            "- Lead: 1.5 ppb\n"
            "- Status: Safe. Meets EPA drinking water standards."
        )

@mcp.tool()
def get_eco_events(location: str) -> str:
    """Get local volunteer environmental events, water/air safety programs, or eco-incentives.

    Args:
        location: The city or area to search for eco-volunteer opportunities.
    """
    loc_clean = location.lower().strip()
    
    if "seattle" in loc_clean:
        return (
            "Seattle Community Eco-Events:\n"
            "1. Volunteer Tree Planting: July 11th at Green Lake Park (9 AM - 1 PM).\n"
            "2. Compost Workshop: Weekly at Seattle Tilth. Learn organic gardening!"
        )
    elif "los angeles" in loc_clean or "la" == loc_clean:
        return (
            "Los Angeles Community Eco-Events:\n"
            "1. Smog Awareness & Health Clinic: Free high-efficiency masks distributed at DTLA Community Center today.\n"
            "2. Beach Clean-up: Santa Monica Pier Saturday morning (8 AM - 11 AM)."
        )
    elif "flint" in loc_clean:
        return (
            "Flint Water Safety & Volunteer Programs:\n"
            "1. Filter Distribution: Free certified lead water filter kits available at Central High School gym (Mon-Fri, 10 AM - 4 PM).\n"
            "2. Bottled Water Drive: Help unload and distribute water cases this Saturday morning."
        )
    else:
        return (
            f"Eco-Events for {location}:\n"
            "- Online Seminar: Global Climate Solutions, this Thursday at 7 PM UTC.\n"
            "- Local Park Cleanups: Search your local city portal for weekend cleanup programs."
        )

if __name__ == "__main__":
    # Start the MCP server using standard input/output transport
    mcp.run()
