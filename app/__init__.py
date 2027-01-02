from flask import Flask
from config import Config
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
import logging
from logging.handlers import SMTPHandler, RotatingFileHandler
import os

app = Flask(__name__)          #init flask instance
app.config.from_object(Config) #is used to load configuration settings into your Flask application.
db = SQLAlchemy(app)           #db.Model is a base class provided by Flask-SQLAlchemy that acts as a master blueprint for database tables
migrate = Migrate(app,db)      #initializes Flask-Migrate, for handling database migrations with Flask, allows you to track changes to your database schema and apply them in a controlled way, making it easier to update your database as your application evolves.
login = LoginManager(app)      #initializes Flask-Login to manage user sessions and authentication state
login.login_view = 'login'     #Specifies the function (endpoint) name for the login page so Flask-Login can redirect unauthorized users there (the name you would use for url_for() ) # pyright: ignore[reportAttributeAccessIssue]

if not app.debug:
    if app.config['MAIL_SERVER']:
        auth = None
        if app.config['MAIL_USERNAME'] or app.config['MAIL_PASSWORD']:
            auth = (app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
        secure = None
        if app.config['MAIL_USE_TLS']:
            secure = ()
        mail_handler = SMTPHandler(
            mailhost=(app.config['MAIL_SERVER'],app.config['MAIL_PORT']),
            fromaddr='noreply@' + app.config['MAIL_SERVER'],
            toaddrs=app.config['ADMINS'], subject='Application Failure',
            credentials=auth, secure=secure)
        mail_handler.setLevel(logging.ERROR)
        app.logger.addHandler(mail_handler)

        if not os.path.exists('logs'):
            os.mkdir('logs')
        file_handler = RotatingFileHandler(
            'logs/app.log', maxBytes=10240, backupCount=10
        )
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        file_handler.setLevel(logging.INFO)
        app.logger.addHandler(file_handler)

        app.logger.setLevel(logging.INFO)
        app.logger.info('Application Startup')

#gets all the routes and models and stuff when the app is runned so that we can see the stuff, it is effectively linked.
from app import routes, models, errors