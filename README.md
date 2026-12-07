# PALbili: Your Store to Door Pal

Same-day shopping and delivery application. Built with Django and PostgreSQL (Supabase).

**Course:** IT317 Project Management, G6
**Developer:** Dezza Karyl P. Narvasa

## Features
### Account & Standard Features
- Account registration with server-side validation and hashed passwords
- Login / Logout (POST-only logout with CSRF protection)
- Role-based dashboards (Customer, Rider, Administrator)
- User profile view and edit (with profile photo upload)

### Core Features (Orders, Stores & Deliveries)
- **Customers:** Browse active stores, place multi-item shopping orders (max 3 pending orders), view order details, edit or cancel pending orders (with delete confirmation)
- **Riders:** View available pending delivery requests, atomically accept deliveries (no double acceptance, max 3 active deliveries), advance delivery status (`Accepted -> Shopping -> Out for Delivery -> Delivered`), and review delivery history
- **Administrators:** Manage participating stores (with `PROTECT` guard on stores with orders), view and filter all orders, and manage user roles and active status

### Security, Validation & Error Handling
- Login required and role/ownership enforcement in views (blocks IDOR access across users)
- Server-side form validation, model constraints, and `transaction.atomic()` for multi-step/concurrent updates
- PRG (Post/Redirect/Get) pattern to prevent duplicate submissions
- Custom `403`, `404`, and `500` error pages (`DEBUG` and secrets configured in `.env`)

## Setup
1. Clone the repository
2. Create and activate a virtual environment:
   `python -m venv venv` then `venv\Scripts\activate`
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in your secret key and database credentials (`DEBUG=False` for custom error pages)
5. Run migrations: `python manage.py migrate`
6. (Optional) Seed sample stores: `python manage.py seed_stores`
7. Create an admin: `python manage.py createsuperuser`
8. Start the server: `python manage.py runserver`

## Running Automated Tests
```bash
python manage.py test
```
