function runUserCode(userInput) {
  return eval(userInput);
}

function delayedNotice() {
  setTimeout("console.log('hi')", 100);
}

module.exports = { runUserCode, delayedNotice };
