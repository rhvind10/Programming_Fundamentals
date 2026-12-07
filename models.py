from datetime import date


class Roulette:
    def __init__(self, duty_id, date, completion_status, notes="", db_id=None):
        self.db_id = db_id
        self.duty_id = duty_id
        self.date = date
        self.completion_status = completion_status
        self.notes = notes

    # Duty ID Property
    @property
    def duty_id(self):
        return self._duty_id

    @duty_id.setter
    def duty_id(self, value):
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ValueError("Duty ID must be a positive integer.")
        self._duty_id = value

    # Date Property
    @property
    def date(self):
        return self._date

    @date.setter
    def date(self, value):
        if not isinstance(value, date):
            raise ValueError("Date must be a valid date.")
        self._date = value

    # Completion Status Property
    @property
    def completion_status(self):
        return self._completion_status

    @completion_status.setter
    def completion_status(self, value):
        if not isinstance(value, bool):
            raise ValueError("Completion status must be True or False.")
        self._completion_status = value

    # Notes Property
    @property
    def notes(self):
        return self._notes

    @notes.setter
    def notes(self, value):
        self._notes = "" if value is None else str(value).strip()


class Duty:
    def __init__(self, title, duty_type, expansion, roulettes=None, db_id=None):
        self.db_id = db_id
        self.title = title
        self.duty_type = duty_type
        self.expansion = expansion
        self.roulettes = [] if roulettes is None else roulettes

    # Title Property
    @property
    def title(self):
        return self._title

    @title.setter
    def title(self, value):
        if not value or not str(value).strip():
            raise ValueError("Title cannot be empty.")
        self._title = str(value).strip()

    # Duty Type Property
    @property
    def duty_type(self):
        return self._duty_type

    @duty_type.setter
    def duty_type(self, value):
        if not value or not str(value).strip():
            raise ValueError("Duty Type cannot be empty.")
        self._duty_type = str(value).strip()

    # Expansion Property
    @property
    def expansion(self):
        return self._expansion

    @expansion.setter
    def expansion(self, value):
        if not value or not str(value).strip():
            raise ValueError("Expansion cannot be empty.")
        self._expansion = str(value).strip()

    # Roulettes Property
    @property
    def roulettes(self):
        return self._roulettes

    @roulettes.setter
    def roulettes(self, value):
        if not isinstance(value, list):
            raise ValueError("Roulettes must be a list.")

        if not all(isinstance(item, Roulette) for item in value):
            raise ValueError("All entries must be Roulette objects.")

        self._roulettes = value


    # Class Methods
    def add_roulette(self, roulette):
        if not isinstance(roulette, Roulette):
            raise ValueError("Must provide a Roulette object.")

        self.roulettes.append(roulette)

