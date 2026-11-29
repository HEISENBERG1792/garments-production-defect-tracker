const USERNAME='admin';
const PASSWORD='admin';
let message = ""; 

const form = document.getElementById('loginForm');
const passwordError = document.getElementById("passwordError");
form.addEventListener('submit', (event) => {
  event.preventDefault();
  const enteredUsername = document.getElementById('username').value;
  const enteredPassword = document.getElementById('password').value;

  if (enteredUsername === USERNAME && enteredPassword === PASSWORD) {
    window.location.href = 'dashboard.html';
  }else{
    // alert('Invalid username or password');
     message = "Wrong username or password";
  }
passwordError.textContent = message;

});