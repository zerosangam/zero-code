#include <stdio.h>

int main()
{
    char ch;
    printf("Enter alphabet element : ");
    scanf("%c", &ch);

    if ('a' || 'e' || 'i' || 'o' || 'u' || 'A' || 'E' || 'I' || 'O' || 'U')
    {
        printf("This is a vovle\n");
    }else{
        printf("This is a consonant\n");

    }

        return 0;
}