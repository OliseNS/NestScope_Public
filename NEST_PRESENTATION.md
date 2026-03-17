# Nest AI: Gulf Coast Avian Monitoring Platform

Nest AI is a specialized platform designed for the monitoring and analysis of bird populations in the Gulf Coast region. It combines natural language data exploration with advanced computer vision to provide comprehensive avian intelligence.

---

## 💬 NestChat
**Text-to-SQL Intelligence**

NestChat allows researchers and conservationists to interact with complex avian datasets using natural language. It translates human questions into precise SQL queries, providing instant insights without requiring database expertise.

- **Natural Language Queries:** Ask questions like *"What are the population trends for Great Blue Herons since 2020?"* or *"Where are the most frequent nesting sites for Roseate Spoonbills?"*
- **Interactive Artifacts:** View results in beautifully rendered tables and charts.
- **Data Export:** Download query results directly as CSV files for further analysis.
- **Secure Access:** Operates on a read-only SQLite database to ensure data integrity.

---

## 👁️ NestVision
**Computer Vision Bird Detection**

NestVision provides automated, high-precision detection and counting of birds from field photography and surveillance imagery.

- **Automated Counting:** Rapidly identify and count bird individuals in high-density colony images.
- **Swift & SwiftID Models:** Uses the **Swift** model for robust detection and the **SwiftID** engine (currently in beta) for species classification.
- **Client-Side Inference:** Leverages ONNX Runtime in the browser for fast, private, and efficient processing without the need for server-side GPU resources.
- **Field Ready:** Designed to handle complex backgrounds and overlapping individuals common in Gulf Coast habitats.

---

## 🛠️ Technology Stack

- **Backend:** FastAPI (Python)
- **Frontend:** Responsive Web Interface (Vanilla CSS/JS)
- **Database:** SQLite (Bird population and observation data)
- **AI/ML:** ONNX Runtime for client-side vision, Large Language Models for Text-to-SQL reasoning.
