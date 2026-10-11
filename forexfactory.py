import requests
import re
import json
import argparse
import time
import os
import sys
import subprocess
import chompjs

DEFAULT_COOKIE = ""
def get_cookie(filepath="cookies.txt"):
    """Reads cookie from file if it exists, otherwise returns default."""
    if os.path.exists(filepath):
        print(f"[INFO] Found {filepath}, overriding default cookie.")
        with open(filepath, 'r') as f:
            return f.read().strip()
    return DEFAULT_COOKIE

def fetch_html(date_str, max_retries=10, timeout=60):
    """Fetches the calendar HTML using curl via subprocess to bypass Cloudflare."""
    url = f"https://www.forexfactory.com/calendar?day={date_str}"
    # url = f"https://www.forexfactory.com/calendar?day=mar31.2026#detail=150797"
    cookie = get_cookie()
    cmd = [
        'curl', '-s', url,
        '--compressed',
        '-H', 'User-Agent: Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0',
        '-H', 'Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        '-H', 'Accept-Language: en-US,en;q=0.5',
        '-H', 'Accept-Encoding: gzip, deflate, br, zstd',
        '-H', f'Referer: {url}',
        '-H', 'Connection: keep-alive',
        '-H', f'Cookie: {cookie}',
        '-H', 'Upgrade-Insecure-Requests: 1',
        '-H', 'Sec-Fetch-Dest: document',
        '-H', 'Sec-Fetch-Mode: navigate',
        '-H', 'Sec-Fetch-Site: same-origin',
        '-H', 'Sec-Fetch-User: ?1',
        '-H', 'Priority: u=0, i',
        '-H', 'Pragma: no-cache',
        '-H', 'Cache-Control: no-cache',
        '-H', 'TE: trailers',
        '--max-time', str(timeout)
    ]
    print(f"[INFO] Target URL: {url}")

    for attempt in range(1, max_retries + 1):
        print(f"[INFO] Attempt {attempt} of {max_retries}...")
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
            if result.returncode == 0:
                html_content = result.stdout.decode('utf-8', errors='ignore')                
                if "window.calendarComponentStates[1] =" in html_content:
                    print("[SUCCESS] Data fetched successfully.")
                    return html_content
                else:
                    print("[WARNING] Request but could't find data (Cloudflare Challenge).")
            else:
                print(f"[ERROR] Curl failed with code {result.returncode}")    
        except subprocess.TimeoutExpired:
            print(f"[ERROR] Request timed out after {timeout} seconds.")
        except Exception as e:
            print(f"[ERROR] Request failed: {e}")
        if attempt < max_retries:
            wait_time = 1 * attempt
            print(f"[INFO] Waiting {wait_time} seconds before retrying...\n")
            time.sleep(wait_time)
    print("[FAILED] Max retries reached. Exiting.")
    return None

def extract_calendar_data(html_content):
    """Extracts the calendarComponentStates JSON-like object using string slicing."""
    marker = "window.calendarComponentStates[1] ="
    start_idx = html_content.find(marker)
    if start_idx != -1:
        print("[SUCCESS] Found calendar component states in HTML.")
        start_idx += len(marker)
        end_idx = html_content.find("</script>", start_idx)
        if end_idx != -1:
            raw_data = html_content[start_idx:end_idx].strip()
            if raw_data.endswith(";"):
                raw_data = raw_data[:-1]
            try:
                json_data = chompjs.parse_js_object(raw_data)
                print("[SUCCESS] Javascript Object parsed successfully.")
                return json_data
            except Exception as e:
                print(f"[WARNING] chompjs parsing failed: {e}. Returning raw string.")
                return raw_data
    print("[ERROR] Could not find window.calendarComponentStates[1] in the HTML.")
    return None

def main():
    parser = argparse.ArgumentParser(description="ForexFactory Calendar Scraper")
    parser.add_argument(
        "--date", 
        type=str, 
        default="mar31.2026", 
        help="Date to scrape (e.g., mar31.2026)"
    )
    args = parser.parse_args()
    html_content = fetch_html(args.date)
    if not html_content:
        sys.exit(1)
    data = extract_calendar_data(html_content)
    if data:
        output_filename = f"ff_data_{args.date}.json"
        if isinstance(data, dict):
            with open(output_filename, 'w') as f:
                json.dump(data, f, indent=4)
            print(f"[INFO] Data successfully saved to {output_filename}")
        else:
            with open(output_filename, 'w') as f:
                f.write(data)
            print(f"[INFO] Raw string data saved to {output_filename}")
if __name__ == "__main__":
    main()