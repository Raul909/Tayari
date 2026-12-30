/// One message in a conversation with Tayari.
class ChatTurn {
  const ChatTurn.fromUser(this.content) : isUser = true;
  const ChatTurn.fromTayari(this.content) : isUser = false;

  final bool isUser;
  final String content;
}
