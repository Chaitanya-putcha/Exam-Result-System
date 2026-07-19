# 🎓 Exam Result System

A simple **Flask-based Exam Result Management System** that enables administrators, faculty, and students to manage and access academic results efficiently.

## 🚀 Features

### 👨‍💼 Admin

* Add and manage students.
* Add and manage faculty members.
* Add and manage subjects.

### 👨‍🏫 Faculty

* Assign students to subjects.
* Enter and update student marks.

### 👨‍🎓 Student

* View subject-wise marks.
* View calculated CGPA.

---

## 🛠️ Tech Stack

* **Backend:** Flask (Python)
* **Database:** MySQL
* **Frontend:** HTML, CSS, Bootstrap
* **Language:** Python 3.8+

---

## 📋 Prerequisites

Before running the project, ensure you have:

* Python 3.8 or later
* MySQL Server
* pip (Python package manager)

---

## ⚙️ Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd <repository-folder>
```

### 2. Create a virtual environment

**PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## 🗄️ Database Setup

Create the database by importing the SQL script:

```
exam_result_system.sql
```

This file contains the required database schema and initial setup.

---

## ▶️ Running the Application

Activate the virtual environment and start the Flask development server:

```powershell
python app.py
```

The application will start on the default Flask development server.

---

## 📁 Project Structure

```text
Exam-Result-System/
│── app.py
│── requirements.txt
│── exam_result_system.sql
│── templates/
│── static/
└── README.md
```

---

## 📌 Future Enhancements

* Student authentication
* Faculty authentication
* Admin dashboard
* Result export (PDF/Excel)
* Attendance management
* Performance analytics and reports

---

## 👨‍💻 Author

Developed as a Flask-based academic project for managing examination results.
