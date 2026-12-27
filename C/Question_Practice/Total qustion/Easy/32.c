#include <stdio.h>

int main()
{
    char ch;
    printf("Enter your Alphabet : \n");
    scanf("%c", &ch);
    if (ch == 'a' || ch == 'e' || ch == 'i' || ch == 'o' || ch == 'u' ||
        ch == 'A' || ch == 'E' || ch == 'I' || ch == 'O' || ch == 'U')
    {
        printf("This is a vovel : \n");
    }
        printf("This is a consonent \n");

    return 0;
}