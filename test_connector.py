import os
import json
from mcp_connector import parse_ics_calendar, parse_eml_email, parse_mbox_archive, query_csv

def generate_mock_files():
    print("Generating mock dataset files...")
    
    # 1. Mock Calendar (.ics)
    ics_content = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Mock Calendar Corp//EN
BEGIN:VEVENT
UID:event-1@mock.com
DTSTART:20260722T100000Z
DTEND:20260722T110000Z
SUMMARY:Developer Sync
DESCRIPTION:Discuss local data connector integrations
LOCATION:Remote Zoom
END:VEVENT
BEGIN:VEVENT
UID:event-2@mock.com
DTSTART:20260723T143000Z
DTEND:20260723T153000Z
SUMMARY:Design Interview
DESCRIPTION:Interview candidate for AI Lead role
LOCATION:Office Room B
END:VEVENT
END:VCALENDAR
"""
    with open("mock_calendar.ics", "w", encoding="utf-8") as f:
        f.write(ics_content)
        
    # 2. Mock Email (.eml)
    eml_content = """From: jesse@genesisgrid.com
To: user@localpc.com
Subject: Update on Genesis Grid
Date: Wed, 22 Jul 2026 10:00:00 -0400
Content-Type: text/plain; charset="utf-8"

Hi Team,

I wanted to let you know that the local data connector has been fully coded. We are ready to begin integration with the main desktop dashboard interface.

Best,
Jesse
"""
    with open("mock_email.eml", "w", encoding="utf-8") as f:
        f.write(eml_content)
        
    # 3. Mock CSV (.csv)
    csv_content = """Date,HeartRate,Steps,ActiveMinutes
2026-07-20,72,8200,45
2026-07-21,68,11400,60
2026-07-22,75,9800,50
"""
    with open("mock_health.csv", "w", encoding="utf-8") as f:
        f.write(csv_content)

def cleanup_mock_files():
    print("\nCleaning up mock dataset files...")
    for filename in ["mock_calendar.ics", "mock_email.eml", "mock_health.csv"]:
        if os.path.exists(filename):
            try:
                os.remove(filename)
                print(f"Removed: {filename}")
            except Exception:
                pass

def run_tests():
    print("==================================================")
    print("RUNNING LOCAL-DATA-MCP-CONNECTOR UNIT TESTS")
    print("==================================================")
    
    try:
        generate_mock_files()
        
        # Test 1: ICS Calendar Parser
        print("\n[TEST 1] Testing ICS Calendar parser...")
        res_ics = parse_ics_calendar("mock_calendar.ics", query="Sync")
        print(f"Results:\n{res_ics}")
        data_ics = json.loads(res_ics)
        assert len(data_ics) == 1, "Expected exactly 1 event matching 'Sync'"
        assert data_ics[0]["summary"] == "Developer Sync", "Calendar summary mismatch"
        print("PASSED!")
        
        # Test 2: EML Email Parser
        print("\n[TEST 2] Testing EML Email parser...")
        res_eml = parse_eml_email("mock_email.eml", query="integration")
        print(f"Results:\n{res_eml}")
        data_eml = json.loads(res_eml)
        assert data_eml["subject"] == "Update on Genesis Grid", "Email subject mismatch"
        assert "Jesse" in data_eml["body_summary"], "Email body mismatch"
        print("PASSED!")
        
        # Test 3: CSV Query Log
        print("\n[TEST 3] Testing CSV Data parser...")
        # Get all rows
        res_csv_all = query_csv("mock_health.csv")
        print(f"All rows:\n{res_csv_all}")
        data_csv_all = json.loads(res_csv_all)
        assert len(data_csv_all) == 3, "Expected 3 rows in CSV"
        
        # Query specific column
        res_csv_query = query_csv("mock_health.csv", query_column="Steps", query_value="11400")
        print(f"Queried row:\n{res_csv_query}")
        data_csv_query = json.loads(res_csv_query)
        assert len(data_csv_query) == 1, "Expected exactly 1 matching CSV row"
        assert data_csv_query[0]["ActiveMinutes"] == "60", "CSV row values mismatch"
        print("PASSED!")
        
        print("\n==================================================")
        print("ALL CONNECTOR UNIT TESTS PASSED!")
        print("==================================================")
        
    except Exception as e:
        print(f"\nUnit tests failed: {e}")
        raise e
    finally:
        cleanup_mock_files()

if __name__ == "__main__":
    run_tests()
