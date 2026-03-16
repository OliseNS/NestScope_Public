#!/usr/bin/env python3
"""
Quick test to verify password protection is working
"""

import requests
import sys

BASE_URL = "http://localhost:8501"

def test_unauthenticated_access():
    """Test that pages require authentication"""
    print("Testing unauthenticated access...")

    # Test main page
    response = requests.get(f"{BASE_URL}/", allow_redirects=False)
    print(f"  GET / -> Status: {response.status_code}")

    # Check if we got the password page
    if "Protected Content" in response.text or "password" in response.text.lower():
        print("  ✓ Password page is shown")
    else:
        print("  ✗ WARNING: Content accessible without password!")
        return False

    # Test chat page
    response = requests.get(f"{BASE_URL}/chat", allow_redirects=False)
    print(f"  GET /chat -> Status: {response.status_code}")

    # Test API endpoint
    response = requests.post(f"{BASE_URL}/api/chat/stream",
                            json={"question": "test"})
    print(f"  POST /api/chat/stream -> Status: {response.status_code}")

    if response.status_code == 401:
        print("  ✓ API endpoint is protected")
    else:
        print("  ✗ WARNING: API accessible without auth!")
        return False

    return True

def test_authentication():
    """Test that authentication works"""
    print("\nTesting authentication with password...")

    session = requests.Session()

    # Try wrong password
    response = session.post(f"{BASE_URL}/api/auth",
                           json={"password": "wrongpassword"})
    print(f"  POST /api/auth (wrong password) -> Status: {response.status_code}")

    if response.status_code == 401:
        print("  ✓ Wrong password rejected")
    else:
        print("  ✗ WARNING: Wrong password accepted!")
        return False

    # Try correct password (from .env)
    from dotenv import load_dotenv
    import os
    load_dotenv()
    correct_password = os.getenv('PASSWORD')

    response = session.post(f"{BASE_URL}/api/auth",
                           json={"password": correct_password})
    print(f"  POST /api/auth (correct password) -> Status: {response.status_code}")

    if response.status_code == 200:
        print("  ✓ Correct password accepted")
    else:
        print("  ✗ WARNING: Correct password rejected!")
        return False

    # Now try accessing a protected page
    response = session.get(f"{BASE_URL}/")
    print(f"  GET / (authenticated) -> Status: {response.status_code}")

    if response.status_code == 200 and "NestScope" in response.text:
        print("  ✓ Authenticated access works")
        return True
    else:
        print("  ✗ WARNING: Can't access content after auth!")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("NestScope Password Protection Test")
    print("=" * 60)

    print("\nMake sure the webapp is running at http://localhost:8501\n")

    try:
        # Test unauthenticated access
        test1 = test_unauthenticated_access()

        # Test authentication
        test2 = test_authentication()

        print("\n" + "=" * 60)
        if test1 and test2:
            print("✓ ALL TESTS PASSED - Password protection is working!")
        else:
            print("✗ TESTS FAILED - Password protection may not be working!")
            sys.exit(1)
        print("=" * 60)

    except requests.exceptions.ConnectionError:
        print("\n✗ ERROR: Cannot connect to webapp at", BASE_URL)
        print("   Make sure the webapp is running first.")
        sys.exit(1)
