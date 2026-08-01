import cv2
import numpy as np

img = cv2.imread("dots.png")

# Convert to HSV
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

# White stars have low saturation and high value
lower = np.array([0, 0, 150])
upper = np.array([180, 50, 255])

mask = cv2.inRange(hsv, lower, upper)

kernel = np.ones((3,3), np.uint8)
mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(mask)

stars = []

for i in range(1, num_labels):
    area = stats[i, cv2.CC_STAT_AREA]

    if area < 3:
        continue

    stars.append({
        "x": centroids[i][0],
        "y": centroids[i][1],
        "area": area
    })

print(len(stars))