#!/usr/bin/env python3
import cv2
import numpy as np

def main():
    print("[+] Loading dots.png...")
    # Load the image
    img = cv2.imread("dots.png")
    if img is None:
        print("[-] Error: Could not find 'dots.jpg' in this directory.")
        return

    # Convert image to HSV color space for accurate color detection
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

    # Red color spans both the lower and upper limits of the HSV Hue channel
    lower_red1 = np.array([0, 70, 50])
    upper_red1 = np.array([10, 255, 255])
    lower_red2 = np.array([165, 70, 50])
    upper_red2 = np.array([180, 255, 255])

    # Create masks to isolate the red pixels
    mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
    mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
    red_mask = mask1 + mask2

    # Expand the mask slightly (1 pixel) to catch any anti-aliased red edges
    kernel = np.ones((2, 2), np.uint8)
    red_mask = cv2.dilate(red_mask, kernel, iterations=1)

    # Replace all detected red text pixels with pure black space background
    img[red_mask > 0] = [0, 0, 0]

    # Save the processed image
    output_filename = "dots_cleaned.jpg"
    cv2.imwrite(output_filename, img)
    print(f"[+] Success! Red hex codes removed. Cleaned image saved as '{output_filename}'")

if __name__ == "__main__":
    main()