## 🌱 About the Project

AgriCashew is a web-based agricultural platform designed to bring cashew farmers and buyers in Andhra Pradesh onto a single digital platform. It helps farmers manage their agricultural activities, connect with nearby farmers, share equipment, and communicate with buyers.

The platform aims to simplify farmer-buyer interactions, improve access to market information, and encourage collaboration within the cashew farming community.

## 🎯 Project Objectives

- Connect cashew farmers directly with buyers.
- Help farmers maintain digital records of their farms and harvests.
- Encourage collaboration through farmer connections and equipment sharing.
- Provide access to cashew market prices and weather information.
- Improve communication between farmers and buyers.
- Build a simple and accessible digital platform for the agricultural community.

## 👥 User Roles

### 1. Farmer

Farmers can:
- Create an account and securely log in.
- Manage personal and farm information.
- Add and manage harvest records.
- Find nearby farmers using saved farm locations.
- Send and receive farmer connection requests.
- Share agricultural equipment with other farmers.
- Approve or delete equipment requests.
- View and respond to contact requests.
- Rate buyers.
- Check cashew prices and weather information.

### 2. Buyer

Buyers can:
- Register and log in securely.
- Manage buyer profile information.
- Browse registered farmers.
- View farmer information.
- Send contact requests to farmers.
- Rate farmers.
- Check cashew prices and weather information.

## 🔄 Application Workflow

1. Users register as either a Farmer or Buyer.
2. Registered users log in to their respective dashboards.
3. Farmers manage their farm details and harvest records.
4. Buyers browse available farmer profiles.
5. Farmers and buyers communicate through contact requests.
6. Farmers connect with other farmers and share equipment.
7. Users access market price and weather information.

## 🖥️ Application Modules

| Module | Description |
|---|---|
| Authentication | Registration, login and session management |
| Farmer Management | Farmer profile and farm information |
| Buyer Management | Buyer profile management |
| Harvest Management | Add and delete harvest records |
| Farmer Connections | Send and respond to connection requests |
| Equipment Sharing | List, request, approve and manage equipment |
| Contact Management | Send and respond to contact requests |
| Rating System | Submit and manage user ratings |
| Market Information | View cashew price information |
| Weather Information | Retrieve weather information |

## 🔐 Security Implementation

AgriCashew includes several security measures:

- Password hashing using bcrypt.
- Session-based user authentication.
- Role-based access for Farmer and Buyer accounts.
- CSRF protection for form submissions.
- Environment variables for database credentials and secret keys.
- Configuration options for secure session cookies.

## 🌦️ External API Integration

### Open-Meteo Weather API

The application integrates with Open-Meteo to retrieve weather information.

Features include:
- Location-based weather information.
- Weather forecast data.
- Weather information to help farmers understand local conditions.

Website: https://open-meteo.com/

## 🗄️ Database Design

AgriCashew uses MySQL to store user information, agricultural records, connections, equipment requests, ratings and market information.

The database contains the following main tables:

- `users`
- `farmers`
- `buyers`
- `farms`
- `harvests`
- `cashew_prices`
- `weather`
- `buyer_ratings`
- `farmer_ratings`
- `farmer_connections`
- `equipment`
- `equipment_requests`
- `contact_requests`

## 📸 Screenshots

Add screenshots of your actual application in the following folders:

```text
screenshots/
├── home.png
├── farmer-registration.png
├── buyer-registration.png
├── farmer-login.png
├── buyer-login.png
├── farmer-dashboard.png
└── buyer-dashboard.png
```

Display them in the README using:

### Home Page
![AgriCashew Home Page](screenshots/home.png)

### Farmer Dashboard
![Farmer Dashboard](screenshots/farmer-dashboard.png)

### Buyer Dashboard
![Buyer Dashboard](screenshots/buyer-dashboard.png)

### Login Page
![Login Page](screenshots/farmer-login.png)

Replace these image paths with your actual screenshot files.

## 🚀 Future Enhancements

The following features can be considered for future development:

- Online buying and selling of cashew products.
- Online payment integration.
- Real-time notifications for requests and updates.
- Advanced farmer and buyer search filters.
- Interactive maps for nearby farmer discovery.
- Multilingual support, including Telugu and English.
- Mobile-friendly application improvements.
- Advanced market price analysis and historical price charts.

## 🧪 Testing

The application can be tested using the following scenarios:

- Farmer and buyer registration.
- Login with valid and invalid credentials.
- Profile creation and updates.
- Harvest record management.
- Farmer connection requests.
- Equipment sharing and approval.
- Contact request management.
- Rating submission.
- Weather and market information display.
- Session logout and access protection.

## 📚 Learning Outcomes

Through this project, the following technical skills were applied:

- Python programming and Flask application development.
- MySQL database design and CRUD operations.
- Frontend development using HTML, CSS and JavaScript.
- Dynamic web pages using Jinja templates.
- User authentication and session management.
- API integration using Open-Meteo.
- Backend and frontend integration.
- Git and GitHub version control.

## 👩‍💻 Developed By

**Yalamanchi Lavanya**

GitHub: https://github.com/YalamanchiLavanya

Project: [AgriCashew Application](https://github.com/YalamanchiLavanya/AgriCashew-Application)

---

**AgriCashew – Connecting Cashew Farmers and Buyers Through Technology 🌱**
