import time

charges = []

class PaymentTimeout(Exception):
    pass

def charge(key, card_token):
    if key in charges: 
        return 

    charges.append(key)

    if card_token == "tok_timeout":
        raise PaymentTimeout 
    elif card_token == "tok_slow":
        time.sleep(0.5)