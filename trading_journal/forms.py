from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField
from wtforms.validators import DataRequired, Length, Email,  EqualTo

username = StringField("Username: ", validators=[DataRequired(), Length(min=2, max=2)])
email = StringField("Email: ", validators=[DataRequired(), Email()])

password = PasswordField("Password: ", validators=[DataRequired(),])
confirm_password = PasswordField("Password: ", validators=[DataRequired(), EqualTo("password")])

