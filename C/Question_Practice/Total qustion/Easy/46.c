#include <stdio.h>

int main()
{
    char ch[50];
    printf("Enter your name : \n");
    scanf("%s", &ch);
    for (int i = 1; i <= 5; i++)
    {
        printf("%s \n",ch);
    }
    

    return 0;
}