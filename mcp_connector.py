import sys
import json
import os
import re
import csv
import mailbox
from email import message_from_bytes
from email.policy import default
from datetime import datetime

def parse_ics_datetime(dt_str):
    # Strip any parameters like ;TZID=... by taking only the part after the colon
    clean_dt = dt_str.split(':')[-1].strip()
    
    # Common formats:
    # 20260722T100000Z (UTC)
    # 20260722T100000 (Local)
    # 20260722 (Date only)
    try:
        if 'T' in clean_dt:
            if clean_dt.endswith('Z'):
                dt = datetime.strptime(clean_dt, "%Y%m%dT%H%M%SZ")
                return dt.strftime("%Y-%m-%d %H:%M:%S UTC")
            else:
                dt = datetime.strptime(clean_dt, "%Y%m%dT%H%M%S")
                return dt.strftime("%Y-%m-%d %H:%M:%S")
        else:
            dt = datetime.strptime(clean_dt, "%Y%m%d")
            return dt.strftime("%Y-%m-%d (All Day)")
    except Exception:
        return clean_dt

def parse_ics_calendar(file_path, query=""):
    if not os.path.exists(file_path):
        return f"Calendar file not found at: {file_path}"
        
    events = []
    current_event = None
    
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if line.startswith("BEGIN:VEVENT"):
                    current_event = {}
                elif line.startswith("END:VEVENT") and current_event is not None:
                    # Filter by query if query is provided
                    summary = current_event.get("summary", "")
                    desc = current_event.get("description", "")
                    if not query or query.lower() in summary.lower() or query.lower() in desc.lower():
                        events.append(current_event)
                    current_event = None
                elif current_event is not None:
                    if ":" in line:
                        key, val = line.split(":", 1)
                        # Handle folded lines (RFC 5545 folding has folded line start with whitespace)
                        if key.startswith("SUMMARY"):
                            current_event["summary"] = val
                        elif key.startswith("DTSTART"):
                            current_event["start"] = parse_ics_datetime(line)
                        elif key.startswith("DTEND"):
                            current_event["end"] = parse_ics_datetime(line)
                        elif key.startswith("DESCRIPTION"):
                            current_event["description"] = val.replace("\\n", "\n")
                        elif key.startswith("LOCATION"):
                            current_event["location"] = val
    except Exception as e:
        return f"Error reading calendar file: {e}"

    if not events:
        return "No matching calendar events found."
        
    # Sort events by start date (best effort)
    events.sort(key=lambda x: x.get("start", ""))
    return json.dumps(events, indent=2)

def extract_email_body(msg):
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disp = str(part.get('Content-Disposition'))
            if content_type == 'text/plain' and 'attachment' not in content_disp:
                payload = part.get_payload(decode=True)
                if payload:
                    body += payload.decode('utf-8', errors='ignore')
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            body = payload.decode('utf-8', errors='ignore')
    return body.strip()

def parse_eml_email(file_path, query=""):
    if not os.path.exists(file_path):
        return f"Email file not found at: {file_path}"
        
    try:
        with open(file_path, 'rb') as f:
            msg = message_from_bytes(f.read(), policy=default)
            
        subject = msg.get('subject', '(No Subject)')
        sender = msg.get('from', '(Unknown Sender)')
        to = msg.get('to', '(Unknown Recipient)')
        date = msg.get('date', '(Unknown Date)')
        body = extract_email_body(msg)
        
        # Verify matching query
        if query:
            q = query.lower()
            match = (q in subject.lower() or 
                     q in sender.lower() or 
                     q in body.lower())
            if not match:
                return "Email loaded, but does not match search query."

        email_data = {
            "subject": subject,
            "from": sender,
            "to": to,
            "date": date,
            "body_summary": body[:1000] + ("..." if len(body) > 1000 else "")
        }
        return json.dumps(email_data, indent=2)
    except Exception as e:
        return f"Error reading EML file: {e}"

def parse_mbox_archive(file_path, query=""):
    if not os.path.exists(file_path):
        return f"MBOX archive file not found at: {file_path}"
        
    matches = []
    try:
        mbox = mailbox.mbox(file_path)
        for idx, msg in enumerate(mbox):
            subject = msg.get('subject', '(No Subject)')
            sender = msg.get('from', '(Unknown Sender)')
            date = msg.get('date', '(Unknown Date)')
            body = extract_email_body(msg)
            
            # Limit search
            if not query or (query.lower() in subject.lower() or 
                             query.lower() in sender.lower() or 
                             query.lower() in body.lower()):
                matches.append({
                    "id": idx,
                    "subject": subject,
                    "from": sender,
                    "date": date,
                    "body_summary": body[:400] + ("..." if len(body) > 400 else "")
                })
                # Cap matches to prevent huge token outputs
                if len(matches) >= 50:
                    break
    except Exception as e:
        return f"Error reading MBOX archive: {e}"

    if not matches:
        return "No matching emails found in archive."
    return json.dumps(matches, indent=2)

def query_csv(file_path, query_column=None, query_value=None, row_limit=100):
    if not os.path.exists(file_path):
        return f"CSV file not found at: {file_path}"
        
    rows = []
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            
            for idx, row in enumerate(reader):
                if idx >= row_limit:
                    break
                    
                if query_column and query_value:
                    val = row.get(query_column, "")
                    if query_value.lower() in val.lower():
                        rows.append(row)
                else:
                    rows.append(row)
    except Exception as e:
        return f"Error reading CSV file: {e}"

    if not rows:
        return "No matching CSV rows found."
    return json.dumps(rows, indent=2)

def main():
    # If arguments are passed, run in CLI mode
    if len(sys.argv) > 1:
        tool_name = sys.argv[1]
        
        if tool_name == "query_calendar":
            if len(sys.argv) < 3:
                print("Error: Missing file_path argument")
                sys.exit(1)
            file_path = sys.argv[2]
            query = sys.argv[3] if len(sys.argv) > 3 else ""
            print(parse_ics_calendar(file_path, query))
            
        elif tool_name == "query_email":
            if len(sys.argv) < 3:
                print("Error: Missing file_path argument")
                sys.exit(1)
            file_path = sys.argv[2]
            query = sys.argv[3] if len(sys.argv) > 3 else ""
            print(parse_eml_email(file_path, query))
            
        elif tool_name == "query_mbox_archive":
            if len(sys.argv) < 3:
                print("Error: Missing file_path argument")
                sys.exit(1)
            file_path = sys.argv[2]
            query = sys.argv[3] if len(sys.argv) > 3 else ""
            print(parse_mbox_archive(file_path, query))
            
        elif tool_name == "query_csv_log":
            if len(sys.argv) < 3:
                print("Error: Missing file_path argument")
                sys.exit(1)
            file_path = sys.argv[2]
            query_col = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "None" else None
            query_val = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "None" else None
            row_limit = int(sys.argv[5]) if len(sys.argv) > 5 else 100
            print(query_csv(file_path, query_col, query_val, row_limit))
            
        else:
            print(f"Error: Unknown CLI tool method: {tool_name}")
            sys.exit(1)
        sys.exit(0)

    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            
            request = json.loads(line)
            method = request.get("method")
            req_id = request.get("id")
            
            if req_id is None:
                continue

            response = {
                "jsonrpc": "2.0",
                "id": req_id
            }

            if method == "initialize":
                response["result"] = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "serverInfo": {
                        "name": "local-data-mcp-connector",
                        "version": "1.0.0"
                    }
                }
            elif method == "tools/list":
                response["result"] = {
                    "tools": [
                        {
                            "name": "query_calendar",
                            "description": "Parse a local iCalendar (.ics) file and query calendar events by search term.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "file_path": {
                                        "type": "string",
                                        "description": "Absolute path to the local .ics calendar file."
                                    },
                                    "query": {
                                        "type": "string",
                                        "description": "Optional search term to filter calendar events."
                                    }
                                },
                                "required": ["file_path"]
                            }
                        },
                        {
                            "name": "query_email",
                            "description": "Parse a local EML (.eml) file to retrieve subject, sender, date, and body contents.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "file_path": {
                                        "type": "string",
                                        "description": "Absolute path to the local .eml email file."
                                    },
                                    "query": {
                                        "type": "string",
                                        "description": "Optional query term to verify in subject, sender, or body."
                                    }
                                },
                                "required": ["file_path"]
                            }
                        },
                        {
                            "name": "query_mbox_archive",
                            "description": "Scan a local MBOX (.mbox) email archive and search for emails matching query terms.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "file_path": {
                                        "type": "string",
                                        "description": "Absolute path to the local .mbox file archive."
                                    },
                                    "query": {
                                        "type": "string",
                                        "description": "Search term to match in subject, sender, or body."
                                    }
                                },
                                "required": ["file_path"]
                            }
                        },
                        {
                            "name": "query_csv_log",
                            "description": "Query rows in a local CSV data file, optionally filtering column values.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "file_path": {
                                        "type": "string",
                                        "description": "Absolute path to the local .csv file."
                                    },
                                    "query_column": {
                                        "type": "string",
                                        "description": "Column name to apply query filter to."
                                    },
                                    "query_value": {
                                        "type": "string",
                                        "description": "Value to match in specified query column (case-insensitive)."
                                    },
                                    "row_limit": {
                                        "type": "integer",
                                        "description": "Maximum number of rows to return (default is 100)."
                                    }
                                },
                                "required": ["file_path"]
                            }
                        }
                    ]
                }
            elif method == "tools/call":
                params = request.get("params", {})
                tool_name = params.get("name")
                arguments = params.get("arguments", {})
                
                file_path = arguments.get("file_path", "")
                
                if tool_name == "query_calendar":
                    query = arguments.get("query", "")
                    output = parse_ics_calendar(file_path, query)
                    is_error = False if not output.startswith("Error") else True
                elif tool_name == "query_email":
                    query = arguments.get("query", "")
                    output = parse_eml_email(file_path, query)
                    is_error = False if not output.startswith("Error") else True
                elif tool_name == "query_mbox_archive":
                    query = arguments.get("query", "")
                    output = parse_mbox_archive(file_path, query)
                    is_error = False if not output.startswith("Error") else True
                elif tool_name == "query_csv_log":
                    query_column = arguments.get("query_column")
                    query_value = arguments.get("query_value")
                    row_limit = arguments.get("row_limit", 100)
                    output = query_csv(file_path, query_column, query_value, row_limit)
                    is_error = False if not output.startswith("Error") else True
                else:
                    output = f"Unknown tool: {tool_name}"
                    is_error = True
                
                response["result"] = {
                    "content": [
                        {
                            "type": "text",
                            "text": output
                        }
                    ],
                    "isError": is_error
                }
            else:
                response["error"] = {
                    "code": -32601,
                    "message": f"Method not found: {method}"
                }

            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stderr.write(f"Error: {e}\n")
            sys.stderr.flush()
            break

if __name__ == "__main__":
    main()
