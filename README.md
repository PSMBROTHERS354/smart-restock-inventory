# Smart Restock — Inventory Alert System

A demand-aware inventory console built to simulate real-world inventory operations. The system continuously monitors product demand, calculates dynamic reorder points, raises and resolves stock alerts, detects anomalous sales activity, and automatically generates restock recommendations.

The application provides a React-based inventory console backed by a FastAPI API, PostgreSQL database, background simulation engine, and Groq-powered AI assistant.

---

## 🚀 Live Demo

### Frontend

[Open Smart Restock Inventory](https://smart-restock-frontend-kffl.onrender.com)

### Backend API

[Open Smart Restock API](https://smart-restock-api-h6gw.onrender.com)

### Interactive API Documentation

[Open Swagger API Docs](https://smart-restock-api-h6gw.onrender.com/docs)

---

## 📌 What It Does

Smart Restock is an inventory decision-support system that combines:

- Demand-aware inventory management
- Dynamic reorder point calculation
- Safety stock
- Stock-level monitoring
- Automated alerts
- Sales anomaly detection
- Automated restock recommendations
- Supplier and lead-time tracking
- Inventory simulation
- AI-powered natural-language queries
- Real-time frontend polling
- PostgreSQL persistence
- Cloud deployment using Render

The system is designed to demonstrate how inventory and supply-chain decisions can be automated using historical demand, current stock, lead times, and business rules.

---

## ✨ Key Features

### 📊 Dashboard

Provides a live overview of inventory health including:

- Total products
- Active alerts
- Products needing reorder
- Total stock value
- Stock-level overview
- Category breakdown
- Live inventory alerts

---

### 📦 Products

The Products page provides:

- Product catalog
- Category grouping
- Current stock
- Stock thresholds
- Supplier information
- Stock-level indicators
- Anomaly indicators
- Reorder information

---

### 🚚 Suppliers

The Suppliers page provides:

- Supplier list
- Lead time information
- Number of supplied products
- Supplier-product relationships

---

### 🧠 Reorder Recommendations

The Recommendations page determines:

- Which products need replenishment
- How much should be ordered
- Why the product requires replenishment
- Current demand level
- Lead-time requirements
- Inventory urgency

Recommendations are sorted according to urgency.

---

### 🚨 Alerts

The Alerts page provides:

- Low-stock alerts
- Critical stock alerts
- Stockout alerts
- Warning and informational alerts
- Alert filtering
- Alert status
- Automatic alert resolution

Each product can maintain at most one active alert to prevent duplicate alerts.

---

### 📈 Anomaly Detection

The Anomalies page detects statistically unusual sales activity using z-score analysis.

It identifies:

- Unusual sales spikes
- Sales drops
- Drop-to-zero events
- Statistically abnormal demand patterns

Detected anomalies can also receive AI-generated explanations and recommended actions.

---

### 📋 Restocks

The Restocks page tracks:

- Restock orders
- Pending orders
- Order quantities
- Supplier information
- Restock progress
- Estimated arrival
- In-flight replenishment activity

Restock orders are automatically created when inventory crosses the configured reorder point.

---

### ⚙️ Simulation

The Simulation page provides a live inventory simulation engine.

The background ticker periodically generates:

- Sales transactions
- Inventory adjustments
- Stock changes
- Alert evaluations
- Restock triggers

A manual "Trigger Tick" operation is also available for testing.

---

## 🤖 AI Features

The application integrates Groq to provide AI-powered inventory analysis.

### AI Inventory Assistant

A floating AI assistant is available throughout the application.

Users can ask natural-language questions such as:

> Which items will run out this week?

> What products need to be reordered?

> Which products have unusual demand?

The AI assistant converts the question into a structured query and returns a summarized inventory response.

---

### AI Anomaly Explanations

For detected anomalies, the AI assistant can generate:

- A short explanation of the anomaly
- Possible business implications
- Recommended action

The application also includes deterministic fallback logic.

If the Groq API is unavailable or an AI request fails, the application continues working using non-AI logic.

---

## ⚙️ Background Simulation Engine

The backend contains a background simulation ticker.

The ticker runs every:

```text
SIMULATION_INTERVAL_SECONDS