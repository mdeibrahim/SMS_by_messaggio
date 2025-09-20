# The code is based on the 'SMS simple example body'

import json
import http.client

Payload = {
  "recipients": [
    {
      "phone": "393382978033"
    }
  ],
  "channels": [
    "sms"
  ],
  "sms": {
    "from": "d2ibflt20nas73cd6bf0",
    "content": [
      {
        "type": "text",
        "text": "Hello! This is a test SMS message."
      }
    ]
  }
}

rdata = Payload  # The dictionary with the contents and 
                 # structure identical to the payload JSON
headers_passed = {'Accept': 'application/json',
                  'Content-Type': 'application/json',
                  'Messaggio-Login':'d27i8lh3fuic73cf8vt0'}

try:
    print("Openning connection.")    
    connection = http.client.HTTPSConnection('msg.messaggio.com')
    print("Connection openned.Preparing request.")
    print("Payload being sent:", json.dumps(rdata, ensure_ascii = False, indent = 2))
    connection.request(
        'POST', 
        '/api/v1/send', 
        body = json.dumps(rdata, ensure_ascii = False), 
        headers = headers_passed
    )
    print("Executing request.")    
    response = connection.getresponse()
    print("The response:{}".format(json.loads(response.read().decode())))
    print("Request executed.")
except Exception as err:
    print("Error occured:")
    raise
finally:
    connection.close()
    print("Connection closed.")