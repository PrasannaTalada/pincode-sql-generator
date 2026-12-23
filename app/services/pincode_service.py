
import requests
import time

BASE_URL = "https://api.postalpincode.in/pincode/"


def get_pincode_details(pincode):

    url = f"{BASE_URL}{pincode}"
    max_retries = 3

    for attempt in range(max_retries):

        try:
            headers = {
                "User-Agent": "Mozilla/5.0 PincodeLookup/1.0",
                "Accept": "application/json"
            }

            response = requests.get(
                url,
                headers=headers,
                timeout=(10, 30)
            )

            # Check HTTP response
            response.raise_for_status()

            # Convert response to JSON
            result = response.json()

            if not result:
                return []

            data = result[0]

            # Check API status
            if data.get("Status") != "Success":
                return []

            post_offices = data.get("PostOffice") or []

            records = []

            # Extract all post offices
            for office in post_offices:
                record = {
                    "pincode": str(
                        office.get("Pincode") or pincode
                    ),
                    "name": office.get("Name"),
                    "state": office.get("State"),
                    "district": office.get("District")
                }

                records.append(record)

            return records

        except requests.RequestException as error:

            print(
                f"Attempt {attempt + 1} failed "
                f"for pincode {pincode}: {error}"
            )

            if attempt == max_retries - 1:
                raise

            time.sleep(2 ** attempt)

    return []
