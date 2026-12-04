# API Contract: Evilest Cookie

* **Team Members:** Ava, Campbell, Theo, Liam, Eli
* **Last Updated:** 2026-11-17

---

## 1. Use Cases

* As a user, I can enter my name upon playing.
* As a user, I can indicate whether I am a returning user.
* As a user, I can view a leaderboard of players with the highest scores.
* As a user, I will receive a shape to trace.

---

## 2. Business Rules

* **Shape Selection:** Users receive a random shape (or one filtered by attribute parameters).
* **Shape Attributes:** Each shape has decimal attributes (`sharpness`, `curviness`, `confusion`, `precision`) ranging from `0.000` to `1.000`.
* **Usernames:** New users cannot choose an existing username; returning users may play multiple times under the same name.
* **Leaderboard:** Displays the top 10 highest scores from **unique** users.
* **Score Calculation:**
  $$\text{Score} = \text{accuracy} \times \frac{\text{confusion} + \text{precision}}{2 \times \text{time}} \times 2500$$

---

## 3. Data Resources

### `Shapes`

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `id` | `integer` | Yes | Unique shape identifier. |
| `image` | `text` | Yes | Filepath or URL to the shape image. |
| `sharpness` | `decimal (0.000–1.000)` | Yes | Frequency of sharp points on the shape. |
| `curviness` | `decimal (0.000–1.000)` | Yes | Frequency of smooth curves on the shape. |
| `confusion` | `decimal (0.000–1.000)` | Yes | Difficulty of determining the correct carving path. |
| `precision` | `decimal (0.000–1.000)` | Yes | Fineness of motor movements required to carve the shape. |

### `RoundRecord`

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `id` | `integer` | Yes | Unique round identifier. |
| `shape_id` | `integer` | Yes | Foreign key referencing `Shapes.id`. |
| `accuracy` | `decimal (0.000–1.000)` | Yes | How accurately the user traced the shape. |
| `time` | `decimal (0.00–600.00)` | Yes | Time taken to finish the shape (in seconds). |
| `username` | `text` | Yes | The player's username. |
| `score` | `double` | Yes | The player's calculated score. |

---

## 4. Endpoint Summary

*Authentication is not required for any endpoint (`Login Required: No`).*

| Endpoint | Method | Path | Description |
| :--- | :--- | :--- | :--- |
| `get_shape` | `GET` | `/api/get_shape` | Retrieve a shape based on optional attribute parameters (`sharpness`, `curviness`, `confusion`, `precision`). |
| `submit` | `POST` | `/api/submit` | Submit a completed round record and calculate score. |
| `leaderboard` | `GET` | `/api/leaderboard` | Retrieve the top 10 unique user scores. |
| `has_user` | `POST` | `/api/has_user` | Check if a username already exists. |

---

## 5. Diagrams

### UX Screen Flow
![UX Screen Flow](./images/ux.png)

### Database UML Diagram
![Database UML Diagram](./images/uml.png)

---

## 6. Error Handling

All error responses return a standard JSON object:
```json
{
  "error": "Descriptive error message"
}
```

| Status Code | Meaning |
| :--- | :--- |
| `400 Bad Request` | Missing required fields or invalid data format/range. |
| `404 Not Found` | Requested resource does not exist. |
| `500 Internal Server Error` | Unexpected server failure. |

---

## 7. Governance & Change Management

* **Proposing Changes:** Open a GitHub issue.
* **Approval Required:** Ava.
* **Team Notification:** Email.
