# 🌎 EarthScape Climate Intelligence Project
The EarthScape Climate Intelligence project is a comprehensive platform designed to provide insights into climate conditions, leveraging advanced data analysis, visualization, and machine learning techniques. This project aims to equip users with a robust toolset for understanding and predicting high-risk climate conditions, ultimately contributing to more informed decision-making and sustainable practices. The core features of this project include a resilient weather API, a machine learning model for predicting climate conditions, and a user-friendly interface for data exploration and visualization.

## 🚀 Key Features
- **Resilient Weather API**: A FastAPI application that aggregates weather data from OpenWeatherMap and Weatherbit APIs, ensuring a reliable and efficient data source.
- **Machine Learning Model**: A trained DecisionTreeClassifier model for predicting high-risk climate conditions, utilizing historical climate data and engineered features.
- **Data Visualization**: Interactive and informative visualizations using Matplotlib, Seaborn, and Plotly, facilitating a deeper understanding of climate trends and patterns.
- **User Management**: A secure and efficient user management system, including admin account creation and password hashing.
- **Session Management**: Streamlit configuration for user session management, ensuring a seamless and personalized experience.

## 🛠️ Tech Stack
- **Frontend**: Streamlit for the web application framework
- **Backend**: FastAPI for the resilient weather API
- **Database**: MongoDB for storing user data and climate information
- **Machine Learning**: Scikit-learn for model training and evaluation
- **Data Analysis**: Pandas, NumPy, and Matplotlib for data manipulation and visualization
- **API Interactions**: Requests for making API calls to OpenWeatherMap and Weatherbit
- **Password Hashing**: Bcrypt for secure password storage
- **Cache Implementation**: For reducing API request overhead

## 📦 Getting Started / Setup Instructions
### Prerequisites
- Python 3.8 or higher
- MongoDB installed and running
- Required libraries installed (Streamlit, FastAPI, Pandas, NumPy, Matplotlib, Scikit-learn, etc.)

### Installation
1. Clone the repository: `git clone https://github.com/your-repo/earth-scape-climate-intelligence.git`
2. Install required libraries: `pip install -r requirements.txt`
3. Set up MongoDB and create a database for the project

### Running Locally
1. Run the application: `streamlit run app.py`
2. Access the application at `http://localhost:8501`

## 📂 Project Structure
```markdown
earth-scape-climate-intelligence/
├── app.py
├── weather_api.py
├── train_model.py
├── create_first_admin.py
├── requirements.txt
├── data/
│   ├── climate_data.csv
│   └── ...
├── models/
│   ├── decision_tree_model.pkl
│   └── ...
├── utils/
│   ├── data_utils.py
│   └── ...
├── config/
│   ├── mongo_config.py
│   └── ...
└── README.md
```

## 📸 Screenshots

## 🤝 Contributing
Contributions are welcome and appreciated. To contribute, please fork the repository, make your changes, and submit a pull request. Ensure that your changes are well-documented and follow the existing code style.

## 📝 License
This project is licensed under the MIT License. See LICENSE for details.

## 📬 Contact
For questions, concerns, or feedback, please contact us at [your-email@example.com](mailto:your-email@example.com).

## 💖 Thanks Message
Thank you for considering the EarthScape Climate Intelligence project. We hope that this platform will contribute to a better understanding of climate conditions and inspire sustainable practices.
This is written by [readme.ai](https://readme-generator-phi.vercel.app/)
