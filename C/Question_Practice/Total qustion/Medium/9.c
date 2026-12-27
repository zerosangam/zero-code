#include <stdio.h>

int main()
{
    char a;
    printf("Enter later :  \n");
    scanf("%c", &a);
    switch (a)
    {
    case 'a':
    case 'e':
    case 'i':
    case 'o':
    case 'u':
    case 'A':
    case 'E':
    case 'I':
    case 'O':
    case 'U':
        printf("THis is  Vowel \n");
        break;

    default:
        printf("This is consonent : \n");
        break;
    }

    return 0;
}