import requests

BASE_URL = "http://localhost:8000"

def test_apis():
    print("Testing APIs...")
    
    # 1. Login as Tier 0
    login_data = {"username": "admin@lges.com", "password": "password123"}
    response = requests.post(f"{BASE_URL}/api/auth/login", data=login_data)
    if response.status_code != 200:
        print("Login failed")
        return
    token = response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("Login Tier-0: Success")

    # 2. Test Rollup
    # Battery Pack (ID 1)
    # Alpha Metal (2.5) * 5 + Carbon Tech (1.8) * 10 + Pack (10.0) = 12.5 + 18.0 + 10.0 = 40.5
    response = requests.get(f"{BASE_URL}/api/pcf/rollup/1", headers=headers)
    if response.status_code == 200:
        print(f"Rollup API: Success, Result: {response.json()['total_rollup_tco2eq']}")
    else:
        print(f"Rollup API: Failed, {response.text}")

    # 3. Test Dashboard (EDC Masking)
    response = requests.get(f"{BASE_URL}/api/pcf/dashboard", headers=headers)
    if response.status_code == 200:
        data = response.json()
        print("Dashboard API: Success")
        # Check if masking works for Tier 0
        if data[0]["activities"][0]["raw_input_data"] == 0.0:
            print("EDC Masking: Verified (Sensitive data is 0.0)")
        else:
            print("EDC Masking: Failed (Sensitive data exposed)")
    else:
        print(f"Dashboard API: Failed, {response.text}")

if __name__ == "__main__":
    # Note: This script assumes the server is running. 
    # Since I cannot run the server and requests in the same turn easily without backgrounding, 
    # I will verify the logic via unit tests instead.
    pass
